import json
import time

import pytest
from conftest import noise, save_jpg
from fastapi.testclient import TestClient

from rewalk import app as app_mod
from rewalk import pipeline
from rewalk.photos import read_photos

PDF = ("report.pdf", b"%PDF-1.4", "application/pdf")
JPG = ("photos", ("a.jpg", b"x", "image/jpeg"))


def fake_run(pdf_path, photos_dir, out_dir, *, progress, **kw):
    """Stands in for pipeline.run: no models. Writes what the app needs, like the real one."""
    progress("Reading the report")
    names = sorted(p.name for p in photos_dir.iterdir())
    res = {"created": "2026-11-30T10:00:00", "pdf": pdf_path.name,
           "settings": {"embedder": kw["embedder"], "picker": kw["picker"], "verdicts": kw["verdicts"]},
           "replaced": names[:1], "set_aside": names[1:2], "no_match": names[2:]}
    (out_dir / "results.json").write_text(json.dumps(res))
    (out_dir / "report.html").write_text("<h1>report</h1><img src=photos/0000.jpg>")
    (out_dir / "photos").mkdir()
    (out_dir / "photos" / "0000.jpg").write_bytes(b"jpg")
    progress("Done")


def failing_run(*args, **kw):
    raise ValueError("no date in the PDF <b>x</b>")


def make_client(runs, **kw):
    """The app only answers to its own Host (127.0.0.1 or localhost), so the test client calls itself localhost, not testserver."""
    app = app_mod.make_app(runs, **kw)
    return TestClient(app, base_url="http://localhost"), app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "run", fake_run)
    c, app = make_client(tmp_path / "runs")
    yield c
    app.state.pool.shutdown(wait=True, cancel_futures=True)  # no worker thread outlives the test


def upload(client, files, data=None):
    return client.post("/api/runs", files=files, data=data or {})


def wait(client, rid):
    for _ in range(100):
        st = client.get(f"/api/runs/{rid}").json()
        if st["state"] in ("done", "failed"):
            return st
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_upload_run_list_and_report(client, tmp_path):
    files = [("pdf", PDF), JPG, ("photos", ("b.png", b"y", "image/png")), ("photos", ("c.heic", b"z", "image/heic")),
             ("photos", ("d.jpg", b"q", "image/jpeg"))]
    rid = upload(client, files, {"verdicts": "false", "embedder": "clip", "report_date": "2018-03-14"}).json()["id"]
    st = wait(client, rid)
    assert st["state"] == "done" and st["progress"] == ["Reading the report", "Done"]
    assert st["options"] == {"report_date": "2018-03-14", "embedder": "clip", "picker": "first", "verdicts": False}
    assert st["counts"] == {"replaced": 1, "set_aside": 1, "no_match": 2}
    assert (tmp_path / "runs" / rid / "inputs" / "report.pdf").exists()
    listed = client.get("/api/runs").json()
    assert [r["id"] for r in listed] == [rid] and listed[0]["pdf"] == "report.pdf"
    assert "<h1>report</h1>" in client.get(f"/runs/{rid}/report.html").text
    assert client.get(f"/runs/{rid}/photos/0000.jpg").content == b"jpg"
    assert client.get(f"/runs/{rid}/../../pyproject.toml").status_code == 404
    assert "Re-Walk" in client.get("/").text
    assert not list((tmp_path / "runs" / rid).glob("*.tmp"))  # status.json is written through a temp file that is swapped in
    again, again_app = make_client(tmp_path / "runs")  # a restart keeps the past run in the list
    assert [r["id"] for r in again.get("/api/runs").json()] == [rid]
    again_app.state.pool.shutdown()


def test_same_second_uploads_get_different_ids(client):
    ids = {upload(client, [("pdf", PDF), JPG]).json()["id"] for _ in range(3)}
    assert len(ids) == 3
    for rid in ids:
        wait(client, rid)


def test_names_are_sanitised_and_non_images_skipped(client, tmp_path):
    files = [("pdf", ("..\\..\\evil.pdf", b"%PDF", "application/pdf")),
             ("photos", ("folder/sub/x.jpg", b"1", "image/jpeg")),
             ("photos", ("other/x.jpg", b"2", "image/jpeg")),  # same base name, different folder
             ("photos", ("../../../escape.jpg", b"3", "image/jpeg")),
             ("photos", ("CON.jpg", b"4", "image/jpeg")),
             ("photos", (".DS_Store", b"5", "application/octet-stream")),
             ("photos", ("sub/._x.jpg", b"7", "image/jpeg")),  # macOS AppleDouble metadata, never a photo
             ("photos", ("notes.txt", b"6", "text/plain"))]
    rid = upload(client, files).json()["id"]
    wait(client, rid)
    saved = sorted(p.name for p in (tmp_path / "runs" / rid / "inputs" / "photos").iterdir())
    assert saved == ["_CON.jpg", "escape.jpg", "x.jpg", "x_2.jpg"]
    assert not (tmp_path / "escape.jpg").exists() and not (tmp_path / "runs" / "escape.jpg").exists()
    assert client.get("/api/runs").json()[0]["pdf"] == "evil.pdf"


@pytest.mark.parametrize("files, text", [
    ([JPG], None),  # no pdf at all: FastAPI's own 422
    ([("pdf", PDF)], "at least one photo"),
    ([("pdf", PDF), ("photos", ("a.txt", b"x", "text/plain"))], "at least one photo"),
    ([("pdf", ("r.txt", b"x", "text/plain")), JPG], ".pdf"),
])
def test_bad_uploads_are_rejected_and_leave_no_run(client, tmp_path, files, text):
    res = upload(client, files)
    assert res.status_code == (400 if text else 422)
    if text:
        assert text in res.json()["detail"]
    assert list((tmp_path / "runs").iterdir()) == []


def test_failed_run_shows_its_error(client, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "run", failing_run)
    rid = upload(client, [("pdf", PDF), JPG]).json()["id"]
    st = wait(client, rid)
    assert st["state"] == "failed" and st["error"] == "no date in the PDF <b>x</b>"
    assert (tmp_path / "runs" / rid / "inputs" / "report.pdf").exists()  # a failed app run keeps its folder
    row = client.get("/api/runs").json()[0]
    assert row["state"] == "failed" and row["error"] == st["error"]


def test_run_interrupted_by_restart_shows_failed(tmp_path):
    d = tmp_path / "runs" / "2026-01-01_000000"
    d.mkdir(parents=True)
    (d / "status.json").write_text(json.dumps({"state": "running", "created": "2026-01-01T00:00:00", "pdf": "r.pdf",
                                               "options": {}, "progress": ["x"]}))
    c, app = make_client(tmp_path / "runs")
    row = c.get("/api/runs").json()[0]
    app.state.pool.shutdown()
    assert row["state"] == "failed" and "interrupted" in row["error"]


def test_unknown_run_is_404(client):
    assert client.get("/api/runs/nope").status_code == 404
    assert client.get("/api/runs/..").status_code == 404


def test_unreadable_photo_is_set_aside(tmp_path):
    save_jpg(noise(1), tmp_path / "good.jpg", "2026:11:14 12:00:00")
    (tmp_path / "bad.jpg").write_bytes(b"\x00\x05\x16\x07 not an image")
    (tmp_path / "cut.jpg").write_bytes((tmp_path / "good.jpg").read_bytes()[:300])  # truncated
    usable, aside = read_photos(tmp_path, "2020-01-01")
    assert [p["name"] for p in usable] == ["good.jpg"]
    assert {p["name"]: p["reason"] for p in aside} == {"bad.jpg": "can't read", "cut.jpg": "can't read"}


def test_windows_device_names_are_renamed_whatever_follows_them():
    taken = set()
    names = ["con .jpg", "nul.tar.jpg", "COM1.png", "ok.jpg"]
    assert [app_mod.safe_name(n, taken) for n in names] == ["_con .jpg", "_nul.tar.jpg", "_COM1.png", "ok.jpg"]


def test_cross_site_post_is_refused_but_same_site_works(client):
    files = [("pdf", PDF), JPG]
    assert client.post("/api/runs", files=files, headers={"Origin": "http://evil.example"}).status_code == 403
    assert client.get("/api/runs", headers={"Origin": "http://evil.example"}).status_code == 403
    ok = client.post("/api/runs", files=files, headers={"Origin": "http://localhost"})
    assert ok.status_code == 200
    wait(client, ok.json()["id"])


def test_status_file_cut_off_by_a_kill_does_not_stop_the_app(tmp_path):
    d = tmp_path / "runs" / "2026-01-01_000000"
    d.mkdir(parents=True)
    (d / "status.json").write_text('{"state": "runn')
    c, app = make_client(tmp_path / "runs")
    assert c.get("/api/runs").json() == []
    app.state.pool.shutdown()


def test_foreign_host_is_refused(client, tmp_path):
    for host in ("evil.example", "evil.example:8000", "localhost.evil.example"):
        assert client.get("/api/runs", headers={"Host": host}).status_code == 403
        assert client.post("/api/runs", files=[("pdf", PDF), JPG], headers={"Host": host}).status_code == 403
    assert list((tmp_path / "runs").iterdir()) == []
    assert client.get("/api/runs", headers={"Host": "127.0.0.1"}).status_code == 200  # no port given: bare names are fine


def test_host_must_carry_the_port_the_app_started_on(tmp_path):
    c, app = make_client(tmp_path / "runs", port=8123)
    assert c.get("/api/runs", headers={"Host": "127.0.0.1:8123"}).status_code == 200
    assert c.get("/api/runs", headers={"Host": "localhost:8123"}).status_code == 200
    assert c.get("/api/runs", headers={"Host": "localhost:9"}).status_code == 403
    assert c.get("/api/runs", headers={"Host": "localhost"}).status_code == 403
    app.state.pool.shutdown()


def test_more_than_a_thousand_photos_are_accepted(client, tmp_path):
    files = [("pdf", PDF)] + [("photos", (f"p{i:04}.jpg", b"x", "image/jpeg")) for i in range(1200)]
    res = upload(client, files)
    assert res.status_code == 200
    rid = res.json()["id"]
    wait(client, rid)
    assert len(list((tmp_path / "runs" / rid / "inputs" / "photos").iterdir())) == 1200


def test_too_big_upload_gets_413_and_leaves_no_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "run", fake_run)
    monkeypatch.setattr(app_mod, "MAX_UPLOAD_BYTES", 2000)
    c, app = make_client(tmp_path / "runs")
    big = [("pdf", PDF), ("photos", ("a.jpg", b"x" * 5000, "image/jpeg"))]
    assert upload(c, big).status_code == 413  # by Content-Length

    def chunks():  # no Content-Length: counted as it arrives
        for _ in range(10):
            yield b"x" * 500
    res = c.post("/api/runs", content=chunks(), headers={"Content-Type": "multipart/form-data; boundary=x"})
    assert res.status_code == 413
    assert list((tmp_path / "runs").iterdir()) == []
    app.state.pool.shutdown()


def test_review_page_is_served_for_a_done_run(client):
    rid = upload(client, [("pdf", PDF), JPG]).json()["id"]
    wait(client, rid)
    page = client.get(f"/runs/{rid}/review")
    assert page.status_code == 200 and 'id="queue"' in page.text and "/static/logic.js" in page.text
    assert client.get("/static/logic.js").status_code == 200


def test_review_page_unknown_or_unsafe_run_is_404(client):
    assert client.get("/runs/nope/review").status_code == 404
    assert client.get("/runs/../review").status_code == 404


def test_review_page_refuses_a_foreign_host(client):
    assert client.get("/runs/x/review", headers={"host": "evil.test"}).status_code == 403


def test_runs_say_where_they_came_from(client, tmp_path):
    rid = upload(client, [("pdf", PDF), JPG]).json()["id"]
    wait(client, rid)
    assert client.get("/api/runs").json()[0]["source"] == "app"
    cli = tmp_path / "runs" / "2020-01-01_000000"  # a run made by the command line has no status.json
    cli.mkdir()
    (cli / "results.json").write_text(json.dumps({"created": "2020-01-01T00:00:00", "pdf": "x.pdf", "settings": {},
                                                  "replaced": [], "set_aside": [], "no_match": []}), encoding="utf-8")
    assert {r["id"]: r["source"] for r in client.get("/api/runs").json()}[cli.name] == "cli"
