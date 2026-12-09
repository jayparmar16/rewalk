"""The updated PDF: places in the reader, the swap in pdf_update, and the API rules. A small PDF made here; no models, no network."""
import hashlib
import json

import numpy as np
import pymupdf
import pytest
from conftest import noise, png, save_jpg
from fastapi.testclient import TestClient

from rewalk import app as app_mod
from rewalk import pdf_update
from rewalk.pdf import read_report

A_BOX = pymupdf.Rect(50, 50, 250, 250)      # photo A: square, on page 1
A_BOX2 = pymupdf.Rect(60, 400, 260, 520)    # the same picture again on page 2, a different shape
B_BOX = pymupdf.Rect(300, 50, 500, 150)     # photo B: 2:1, on page 1
C_BOX = pymupdf.Rect(50, 50, 250, 250)      # photo C: on page 3, which is rotated
D_BOX = pymupdf.Rect(50, 50, 250, 250)      # photo D: has a half-transparent soft mask, on page 4


@pytest.fixture
def report(tmp_path):
    """A 4-page PDF: A on pages 1 and 2 (one xref, two shapes), B on page 1, C on page 3 (page rotated), D with a half-transparent mask on page 4."""
    doc = pymupdf.open()
    for i in range(1, 5):
        doc.new_page().insert_text((50, 30), f"Item text on page {i}")
    doc[0].insert_image(A_BOX, stream=png(noise(1)))
    xref = doc[0].get_images()[0][0]
    doc[1].insert_image(A_BOX2, xref=xref, keep_proportion=False)
    doc[0].insert_image(B_BOX, stream=png(noise(2, (400, 200))))
    doc[2].insert_image(C_BOX, stream=png(noise(3)))
    doc[2].set_rotation(90)
    rgba = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 200), True)
    rgba.set_rect(rgba.irect, (10, 120, 200, 128))  # half transparent
    doc[3].insert_image(D_BOX, pixmap=rgba)
    doc.set_metadata({"creationDate": "D:20200115093000-05'00'"})
    src = tmp_path / "inputs" / "report.pdf"
    src.parent.mkdir()
    doc.save(src)
    return src


@pytest.fixture
def setup(report, tmp_path):
    """(results dict, photos folder, the read report). The new photos are 400x300 noise (a different shape from every box)."""
    rep = read_report(report, tmp_path)
    photos = tmp_path / "inputs" / "photos"
    photos.mkdir()
    for n in range(1, 5):
        save_jpg(noise(50 + n, (400, 300)), photos / f"new{n}.jpg", f"2026:11:1{n} 12:00:00")
    v = {"same_item": "yes", "verdict": "worse", "reason": "rust"}
    row = lambda pid, n: {"report_photo": pid, "name": f"new{n}.jpg", "date": f"2026-11-1{n}T12:00:00", "verdict": v, "score": 0.9,
                          "top": [{"id": p["id"], "score": 0.5} for p in rep["photos"]][:5]}
    res = {"report_date": "2020-01-15", "report": {"photos": rep["photos"], "n_pages": 4}, "page_sizes": {str(k): v for k, v in rep["page_sizes"].items()},
           "replaced": [row(i, n) for n, i in enumerate(sorted(p["id"] for p in rep["photos"]), 1)]}
    return res, photos, rep


def pixels(path, n):
    with pymupdf.open(path) as doc:
        pix = doc[n].get_pixmap(dpi=72)
        return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n).astype(int)


def test_reader_gives_every_copy_a_place_and_the_page_sizes(report, tmp_path):
    rep = read_report(report, tmp_path)
    a = next(p for p in rep["photos"] if p["pages"] == [1, 2])
    assert [(pl["page"], pl["rect"]) for pl in a["places"]] == [(1, [50.0, 50.0, 250.0, 250.0]), (2, [60.0, 400.0, 260.0, 520.0])]
    assert len({pl["xref"] for pl in a["places"]}) == 1 and rep["page_sizes"][1] == [595.0, 842.0]
    assert all(p["places"] for p in rep["photos"]) and set(rep["page_sizes"]) == set(rep["pages"])
    old = read_report(report, tmp_path / "old", near_dup=False)  # the old reader still gives the same ids and pages, plus places
    assert [(p["id"], p["pages"]) for p in old["photos"]] == [(p["id"], p["pages"]) for p in rep["photos"]] and all(p["places"] for p in old["photos"])


def test_merged_near_duplicates_keep_a_place_for_each_xref(tmp_path):
    from test_reader import jpeg, make_pdf, picture
    a = picture(1)
    pdf = make_pdf(tmp_path / "twice.pdf", [[jpeg(a, 95)], [jpeg(picture(2), 95)], [jpeg(a, 60)]])
    rep = read_report(pdf, tmp_path / "out")
    merged = rep["photos"][0]
    assert merged["pages"] == [1, 3] and [pl["page"] for pl in merged["places"]] == [1, 3] and len({pl["xref"] for pl in merged["places"]}) == 2


def test_swap_puts_the_new_photo_at_every_place_and_changes_nothing_else(setup, report, tmp_path):
    res, photos, rep = setup
    a = next(p for p in rep["photos"] if p["pages"] == [1, 2])
    jobs = {a["id"]: (next(r for r in res["replaced"] if r["report_photo"] == a["id"]), {"status": "accepted"})}
    before = hashlib.sha256(report.read_bytes()).hexdigest()
    out = tmp_path / "out.pdf"
    info = pdf_update.make_pdf(report, photos, res, jobs, out)
    assert hashlib.sha256(report.read_bytes()).hexdigest() == before  # the original is never changed
    assert info["photos"] == 1 and info["places"] == 2
    assert len(info["skipped"]) == 1 and "different shapes" in info["skipped"][0]  # A is drawn 1:1 on page 1 and 5:3 on page 2
    with pymupdf.open(report) as o, pymupdf.open(out) as n:
        assert len(n) == len(o) + 1 and "Updated photos" in n[-1].get_text() and a["id"] in n[-1].get_text()
        for i in range(len(o)):
            assert o[i].get_text().strip() in n[i].get_text()  # the text is still there
        assert "Photo updated 2026-11-12" in n[0].get_text() and "Photo updated 2026-11-12" in n[1].get_text()
        xref = n[0].get_images()[0][0]
        assert n[1].get_images()[0][0] == xref and n[0].get_image_rects(xref) == o[0].get_image_rects(o[0].get_images()[0][0])  # same place, same size
        assert n[1].get_image_rects(xref)[0] == pymupdf.Rect(A_BOX2)
        assert n.xref_get_key(xref, "SMask")[1] in ("null", "")
        count = lambda d: sum("/Subtype /Image" in d.xref_object(x) for x in range(1, d.xref_length()))
        assert count(n) <= count(o)  # the new JPEG is stored in the old image object, not added beside it (that would double the file)
        # a 400x300 photo cut to the 1:1 box is 300x300; it is below 150 dpi at 200 pt, so it is not enlarged
        assert (n.extract_image(xref)["width"], n.extract_image(xref)["height"]) == (300, 300)
    # a pixel diff: outside the photo and its "Photo updated" line, page 1 is the same as before
    d = np.abs(pixels(report, 0) - pixels(out, 0)).sum(axis=2) > 0
    d[50:262, 50:250] = False  # photo A and the line under it
    assert not d.any()
    assert (np.abs(pixels(report, 0) - pixels(out, 0)).sum(axis=2)[60:240, 60:240] > 0).mean() > 0.5  # and the photo did change
    # B was not in the jobs: its image is byte for byte the same
    with pymupdf.open(report) as o, pymupdf.open(out) as n:
        ob, nb = o[0].get_images()[1][0], n[0].get_images()[1][0]
        assert o.extract_image(ob)["image"] == n.extract_image(nb)["image"]


def test_a_rotated_page_is_skipped_with_a_note_not_broken(setup, report, tmp_path):
    res, photos, rep = setup
    c = next(p for p in rep["photos"] if p["pages"] == [3])
    jobs = {c["id"]: (next(r for r in res["replaced"] if r["report_photo"] == c["id"]), {"status": "accepted"})}
    out = tmp_path / "out.pdf"
    info = pdf_update.make_pdf(report, photos, res, jobs, out)
    assert info["photos"] == 0 and info["places"] == 0 and "rotated" in info["skipped"][0] and c["id"] in info["skipped"][0]
    with pymupdf.open(report) as o, pymupdf.open(out) as n:
        assert o.extract_image(o[2].get_images()[0][0])["image"] == n.extract_image(n[2].get_images()[0][0])["image"]
        assert "Photo updated" not in n[2].get_text() and c["id"] in n[-1].get_text()


def test_a_photo_with_a_soft_mask_loses_the_mask_and_still_shows_the_new_photo(setup, report, tmp_path):
    res, photos, rep = setup
    d = next(p for p in rep["photos"] if p["pages"] == [4])
    with pymupdf.open(report) as o:  # D has a half-transparent mask in the original, as many PCA photos do
        assert o[3].get_images()[0][1] != 0
    jobs = {d["id"]: (next(r for r in res["replaced"] if r["report_photo"] == d["id"]), {"status": "changed", "verdict": "same"})}
    out = tmp_path / "out.pdf"
    pdf_update.make_pdf(report, photos, res, jobs, out)
    with pymupdf.open(out) as n:
        assert n[3].get_images()[0][1] == 0  # no smask: the new photo is not cut by the old mask
        assert "changed to same" in n[-1].get_text()


def test_decisions(setup):
    res, _, rep = setup
    ids = [r["report_photo"] for r in res["replaced"]]
    a, b, c, d = ids
    none = pdf_update.decisions(res, {})
    assert none["undecided"] == ids and none["jobs"] == {} and none["conflicts"] == []
    rv = {a: {"status": "accepted"}, b: {"status": "wrong_match", "match": "none"}, c: {"status": "wrong_match"}, d: {"status": "changed", "verdict": "same"}}
    got = pdf_update.decisions(res, rv)
    assert got["undecided"] == [] and list(got["jobs"]) == [a, d] and got["conflicts"] == []  # kept ones make no job
    rv[b] = {"status": "wrong_match", "match": c}  # b's new photo goes to c, which nobody else wants
    got = pdf_update.decisions(res, rv)
    assert list(got["jobs"]) == [a, c, d] and got["jobs"][c][0]["report_photo"] == b
    rv[c] = {"status": "accepted"}  # now c has two new photos: b's (re-picked) and its own
    got = pdf_update.decisions(res, rv)
    assert got["conflicts"] == [(c, ["new2.jpg", "new3.jpg"])]


@pytest.fixture
def env(setup, report, tmp_path):
    res, photos, rep = setup
    runs = tmp_path / "runs"
    d = runs / "r1"
    (d / "inputs").mkdir(parents=True)
    (d / "inputs" / "report.pdf").write_bytes(report.read_bytes())
    (d / "inputs" / "photos").mkdir()
    for f in photos.iterdir():
        (d / "inputs" / "photos" / f.name).write_bytes(f.read_bytes())
    res.update(created="2026-11-30T10:00:00", pdf="r.pdf", settings={"embedder": "megaloc", "picker": "first", "verdicts": True},
               pages={}, set_aside=[], no_match=[])
    (d / "results.json").write_text(json.dumps(res))
    (d / "status.json").write_text(json.dumps({"state": "done", "created": "2026-11-30T10:00:00", "pdf": "r.pdf", "options": {}, "progress": []}))
    app = app_mod.make_app(runs)
    yield TestClient(app, base_url="http://localhost"), d, [r["report_photo"] for r in res["replaced"]]
    app.state.pool.shutdown(wait=True, cancel_futures=True)


def review(c, pid, **kw):
    assert c.post("/api/runs/r1/review", json={"report_photo": pid, **kw}).status_code == 200


def test_the_pdf_button_rules(env):
    c, d, (a, b, cc, dd) = env
    assert c.get("/api/runs/r1/pdf").json() == {} and c.get("/api/runs/r1/report_updated.pdf").status_code == 404
    r = c.post("/api/runs/r1/pdf")
    assert r.status_code == 409 and "4 photos still to decide" in r.json()["detail"]
    review(c, a, status="accepted")
    review(c, b, status="wrong_match", match="none")
    assert "2 photos still to decide" in c.post("/api/runs/r1/pdf").json()["detail"]
    review(c, cc, status="wrong_match", match=b)       # c's new photo is re-picked onto b (it is in c's top 5)
    review(c, dd, status="accepted")
    assert not (d / "report_updated.pdf").exists()
    r = c.post("/api/runs/r1/pdf")
    assert r.status_code == 200 and r.json()["photos"] == 3 and r.json()["at"] and "different shapes" in r.json()["skipped"][0]
    pdf = c.get("/api/runs/r1/report_updated.pdf")
    assert pdf.status_code == 200 and pdf.content[:5] == b"%PDF-" and pdf.headers["content-type"] == "application/pdf"
    assert c.get("/api/runs/r1/pdf").json()["photos"] == 3
    assert (d / "inputs" / "report.pdf").read_bytes() != pdf.content


def test_re_pick_goes_to_the_chosen_photo_and_a_conflict_is_named(env):
    c, d, (a, b, cc, dd) = env
    review(c, a, status="accepted")
    review(c, b, status="wrong_match", match=a)        # b's photo goes to a as well
    review(c, cc, status="wrong_match", match="none")
    review(c, dd, status="wrong_match", match="none")
    r = c.post("/api/runs/r1/pdf")
    assert r.status_code == 409 and a in r.json()["detail"] and "new1.jpg" in r.json()["detail"] and "new2.jpg" in r.json()["detail"]
    assert not (d / "report_updated.pdf").exists()
    review(c, b, status="wrong_match", match="none")   # fixed: the first photo is kept; only a is replaced
    assert c.post("/api/runs/r1/pdf").json()["photos"] == 1


def test_everything_kept_is_refused(env):
    c, d, ids = env
    for i in ids:
        review(c, i, status="wrong_match", match="none")
    assert "kept" in c.post("/api/runs/r1/pdf").json()["detail"]


def test_old_runs_without_places_say_to_re_run(env):
    c, d, ids = env
    res = json.loads((d / "results.json").read_text())
    for p in res["report"]["photos"]:
        del p["places"]
    (d / "results.json").write_text(json.dumps(res))
    r = c.post("/api/runs/r1/pdf")
    assert r.status_code == 409 and "re-run this report" in r.json()["detail"]


def test_pdf_routes_unknown_not_done_and_foreign_origin(env):
    c, d, ids = env
    assert c.post("/api/runs/nope/pdf").status_code == 404 and c.get("/api/runs/nope/report_updated.pdf").status_code == 404
    st = json.loads((d / "status.json").read_text())
    (d / "status.json").write_text(json.dumps({**st, "state": "running"}))
    assert c.post("/api/runs/r1/pdf").status_code == 409
    (d / "status.json").write_text(json.dumps(st))
    assert c.post("/api/runs/r1/pdf", headers={"Origin": "http://evil.example"}).status_code == 403
    assert c.post("/api/runs/r1/pdf", headers={"Host": "evil.example"}).status_code == 403


def test_pipeline_carries_places_and_page_sizes_and_the_report_has_no_pages_view(pdf_path, tmp_path, monkeypatch):
    from test_pipeline import fake, fake_ask

    from rewalk import match
    from rewalk.pipeline import run
    monkeypatch.setitem(match.CUTOFF["first"], "fake", 0.9)
    photos = tmp_path / "photos"
    photos.mkdir()
    save_jpg(noise(1), photos / "a.jpg", "2026:11:15 12:00:00")
    res = run(pdf_path, photos, tmp_path / "run", embedder=fake, ask=fake_ask, progress=lambda m: None)
    assert all(p["places"] for p in res["report"]["photos"]) and res["page_sizes"]["1"] == [595.0, 842.0]
    assert json.loads((tmp_path / "run" / "results.json").read_text())["report"]["photos"][0]["places"][0]["page"] == 1
    html = (tmp_path / "run" / "report.html").read_text(encoding="utf-8")
    assert 'id="tab-pages"' not in html and 'class="ol"' not in html and "Make updated PDF" not in html  # the Pages view moved to /runs/<id>/review
    assert '<a id="open-review" hidden' in html and "innerHTML" not in html


def test_report_for_an_old_run_without_places_still_builds(tmp_path):
    from rewalk import web_report
    photos = [{"id": "a", "pages": [3, 9], "path": "report_photos/a.jpg", "caption": "<b>x</b>", "text": ""}]
    v = {"same_item": "yes", "verdict": "same", "reason": "same"}
    res = {"pdf": "r.pdf", "created": "2026-11-30T10:00:00", "report_date": "2018-03-14", "settings": {"embedder": "m", "picker": "first", "verdicts": True},
           "report": {"photos": photos}, "pages": {"3": "pages/p003.png"},
           "replaced": [{"report_photo": "a", "name": "n.jpg", "image": "photos/0.jpg", "date": "2026-11-14T12:00:00", "score": 0.3, "verdict": v}],
           "set_aside": [], "no_match": [], "newer_found": [], "no_new_photo": []}
    web_report.write_report(res, tmp_path / "report.html")
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert 'class="ol"' not in html and "pages 3, 9" in html and "&lt;b&gt;x&lt;/b&gt;" in html and "<b>x</b>" not in html
