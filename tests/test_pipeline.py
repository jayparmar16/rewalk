import json
import shutil

import numpy as np
import pytest
from conftest import noise, save_jpg

from rewalk import match
from rewalk.pipeline import run


def fake(images):
    """A cheap stand-in for an embedding model: an 8x8 gray thumbnail, centred and normalised."""
    v = np.stack([np.asarray(im.convert("L").resize((8, 8)), dtype=float).ravel() for im in images])
    v -= v.mean(axis=1, keepdims=True)
    return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)


def fake_ask(prompt, images, schema):
    if "choice" in schema["properties"]:
        return {"choice": 1}  # the first candidate
    return {"same_item": "yes", "verdict": "repaired", "reason": "looks new", "_usage": {"tokens_in": 10, "tokens_out": 5, "seconds": 0.1}}


@pytest.mark.parametrize("picker", ["first", "vlm"])
def test_end_to_end(pdf_path, tmp_path, monkeypatch, picker):
    monkeypatch.setitem(match.CUTOFF["first"], "fake", 0.9)
    photos = tmp_path / "photos"
    photos.mkdir()
    photo_a = noise(1)  # the same picture as the report's photo A (page 1)
    save_jpg(photo_a, photos / "a_old.jpg", "2026:11:14 12:00:00")
    save_jpg(photo_a, photos / "a_newest.jpg", "2026:11:15 12:00:00")
    save_jpg(noise(99), photos / "stranger.jpg", "2026:11:14 12:00:00")   # matches nothing
    save_jpg(photo_a, photos / "too_old.jpg", "2001:01:01 12:00:00")
    save_jpg(photo_a, photos / "undated.jpg")

    lines = []
    res = run(pdf_path, photos, tmp_path / "run", embedder=fake, picker=picker, ask=fake_ask, progress=lines.append)

    assert {p["name"]: p["reason"] for p in res["set_aside"]} == {"too_old.jpg": "older than report", "undated.jpg": "needs a date"}
    if picker == "first":
        assert [r["name"] for r in res["replaced"]] == ["a_newest.jpg"]
        assert res["replaced"][0]["report_photo"] == "p001_1"
        assert res["replaced"][0]["verdict"]["verdict"] == "repaired"
        assert [m["name"] for m in res["newer_found"]] == ["a_old.jpg"]
        assert [m["name"] for m in res["no_match"]] == ["stranger.jpg"]
        assert "p001_1" not in res["no_new_photo"] and len(res["no_new_photo"]) == 3
    else:  # the fake VLM always picks candidate 1, so every usable photo is matched
        assert res["no_match"] == [] and len(res["replaced"]) >= 1
    assert lines and (tmp_path / "run" / "results.json").exists()
    html = (tmp_path / "run" / "report.html").read_text(encoding="utf-8")
    assert "AI-edited" in html and "a_newest.jpg" in html
    assert json.loads((tmp_path / "run" / "results.json").read_text())["report_date"] == "2020-01-15"


def test_report_without_photos_lists_new_photos_as_no_match(tmp_path):
    import pymupdf
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "a scanned report")
    doc.save(tmp_path / "empty.pdf")
    (tmp_path / "photos").mkdir()
    save_jpg(noise(1), tmp_path / "photos" / "x.jpg", "2026:11:14 12:00:00")
    res = run(tmp_path / "empty.pdf", tmp_path / "photos", tmp_path / "run", report_date="2018-03-14", embedder=fake, progress=lambda m: None)
    assert [m["name"] for m in res["no_match"]] == ["x.jpg"] and res["replaced"] == []


def test_unreadable_photo_is_listed_in_the_report_and_failed_cli_run_leaves_no_folder(pdf_path, tmp_path):
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / "._x.jpg").write_bytes(b"not an image")
    res = run(pdf_path, photos, tmp_path / "run", embedder=fake, progress=lambda m: None)
    assert res["set_aside"][0]["reason"] == "can't read" and res["set_aside"][0]["image"] is None
    assert "._x.jpg" in (tmp_path / "run" / "report.html").read_text(encoding="utf-8")
    with pytest.raises(Exception):
        run(tmp_path / "missing.pdf", photos, tmp_path / "newrun", embedder=fake, progress=lambda m: None)
    assert not (tmp_path / "newrun").exists()


def test_inputs_already_in_the_run_folder_are_not_copied_onto_themselves(pdf_path, tmp_path, monkeypatch):
    monkeypatch.setitem(match.CUTOFF["first"], "fake", 0.9)
    out = tmp_path / "run"
    (out / "inputs" / "photos").mkdir(parents=True)
    shutil.copy(pdf_path, out / "inputs" / "report.pdf")
    save_jpg(noise(1), out / "inputs" / "photos" / "a.jpg", "2026:11:14 12:00:00")
    res = run(out / "inputs" / "report.pdf", out / "inputs" / "photos", out, embedder=fake, progress=lambda m: None)
    assert res["pdf"] == "report.pdf" and (out / "report.html").exists()


def test_report_html_has_summary_filters_pages_and_escapes_everything(tmp_path):
    from rewalk import web_report
    evil = "<script>alert(1)</script>"
    ph = lambda i, pages: {"id": i, "pages": pages, "path": f"report_photos/{i}.jpg"}
    rep = lambda i, v: {"report_photo": i, "name": "new_" + i + ".jpg", "image": f"photos/{i}.jpg", "date": "2026-11-14T12:00:00", "score": 0.5, "verdict": v}
    v = lambda k, reason: {"same_item": "yes", "verdict": k, "reason": reason}
    res = {"pdf": evil + ".pdf", "created": "2026-11-30T10:00:00", "report_date": "2018-03-14",
           "settings": {"embedder": "megaloc", "picker": "first", "verdicts": True},
           "report": {"photos": [ph("a", [30, 156]), ph("b", [2]), ph("c", [3]), ph("d", [4])]},
           "pages": {"30": "pages/p030.png", "156": "pages/p156.png", "2": "pages/p002.png"},
           "replaced": [rep("b", v("same", "same wall")), rep("a", v("worse", evil)), rep("c", {"error": evil}), rep("d", None)],
           "set_aside": [{"name": evil, "image": None, "reason": "needs a date"}],
           "no_match": [], "newer_found": [], "no_new_photo": ["d"]}
    web_report.write_report(res, tmp_path / "report.html")
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<script>alert(1)" not in html and html.count("&lt;script&gt;alert(1)&lt;/script&gt;") >= 4
    assert "AI-edited" in html and 'href="../../"' in html and "pages 30, 156" in html and 'loading="lazy"' in html
    assert '<li><b>4</b><span>Replaced</span>' in html and '<li><b>1</b><span>Worse</span>' in html and '<li><b>2</b><span>No verdict</span>' in html
    assert 'data-f="worse"' in html and 'data-f="cant_tell"' in html and "<button" in html and 'data-f="none"' in html
    assert html.index('data-v="worse"') < html.index('data-v="same"') < html.index('data-v="none"')  # worst first
