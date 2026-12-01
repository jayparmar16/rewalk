"""Review, sign-off and CSV export endpoints. A finished run is written by hand; no models, no pipeline."""
import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from rewalk import app as app_mod


def make_run(runs, rid="2026-11-30_100000", state="done"):
    d = runs / rid
    d.mkdir(parents=True)
    (d / "status.json").write_text(json.dumps({"state": state, "created": "2026-11-30T10:00:00", "pdf": "r.pdf", "options": {}, "progress": []}))
    v = {"same_item": "yes", "verdict": "same", "reason": "same wall"}
    photos = [{"id": i, "pages": [n], "path": f"report_photos/{i}.jpg", "caption": c, "text": ""}
              for i, n, c in [("a", 1, '=HYPERLINK("http://evil")'), ("b", 2, "Roof"), ("c", 3, "Door"), ("d", 4, "Floor")]]
    top = [{"id": i, "score": s} for i, s in [("a", 0.9), ("b", 0.5), ("c", 0.4)]]
    res = {"created": "2026-11-30T10:00:00", "pdf": "r.pdf", "settings": {"embedder": "megaloc", "picker": "first", "verdicts": True},
           "report": {"photos": photos},
           "replaced": [{"report_photo": "a", "name": "x.jpg", "score": 0.9, "verdict": v, "top": top, "flags": ["AI says same", "close"]},
                        {"report_photo": "b", "name": "y.jpg", "score": 0.3, "verdict": {"error": "boom"}, "top": top[1:], "flags": []}],
           "set_aside": [], "no_match": []}
    (d / "results.json").write_text(json.dumps(res))
    return d


@pytest.fixture
def env(tmp_path):
    runs = tmp_path / "runs"
    app = app_mod.make_app(runs)
    rid = make_run(runs).name
    yield TestClient(app, base_url="http://localhost"), runs, rid
    app.state.pool.shutdown(wait=True, cancel_futures=True)  # no worker thread outlives the test


def post(c, rid, **body):
    return c.post(f"/api/runs/{rid}/review", json=body)


def test_review_round_trip_and_the_file_is_written_whole(env):
    c, runs, rid = env
    assert c.get(f"/api/runs/{rid}/review").json() == {}
    assert post(c, rid, report_photo="a", status="accepted", note="looks right").status_code == 200
    ch = post(c, rid, report_photo="b", status="changed", verdict="worse", note="")
    assert ch.json()["verdict"] == "worse" and ch.json()["at"]
    got = c.get(f"/api/runs/{rid}/review").json()
    assert got["a"]["status"] == "accepted" and got["a"]["note"] == "looks right" and got["b"]["status"] == "changed"
    assert json.loads((runs / rid / "review.json").read_text()) == got
    assert not list((runs / rid).glob("*.tmp"))  # swapped in from a temp file
    assert post(c, rid, report_photo="a", status="wrong_match", match="b").status_code == 200  # a new decision replaces the old one
    again = c.get(f"/api/runs/{rid}/review").json()["a"]
    assert again["status"] == "wrong_match" and again["match"] == "b" and "verdict" not in again
    assert post(c, rid, report_photo="a", status="clear").status_code == 200
    assert list(c.get(f"/api/runs/{rid}/review").json()) == ["b"]
    assert next(r for r in c.get("/api/runs").json() if r["id"] == rid)["reviewed"] == 1


@pytest.mark.parametrize("body, code", [
    ({"report_photo": "a", "status": "approved"}, 422),                          # not a status
    ({"report_photo": "zzz", "status": "accepted"}, 400),                        # not a replaced photo
    ({"report_photo": "d", "status": "accepted"}, 400),                          # in the report, but not replaced
    ({"report_photo": "a", "status": "changed"}, 400),                           # changed needs a verdict
    ({"report_photo": "a", "status": "changed", "verdict": "fine"}, 400),        # not one of verdict.VERDICT
    ({"report_photo": "a", "status": "accepted", "verdict": "worse"}, 400),      # only changed has a verdict
    ({"report_photo": "a", "status": "accepted", "match": "b"}, 400),            # only wrong_match has a match
    ({"report_photo": "a", "status": "wrong_match", "match": "d"}, 400),         # d is not in a's top
    ({"report_photo": "b", "status": "wrong_match", "match": "a"}, 400),         # a is not in b's top
    ({"report_photo": "a", "status": "accepted", "note": "x" * 2001}, 422),      # too long
    ({"report_photo": "a", "status": "accepted", "note": 5}, 422),
])
def test_bad_reviews_are_refused_and_save_nothing(env, body, code):
    c, runs, rid = env
    assert c.post(f"/api/runs/{rid}/review", json=body).status_code == code
    assert not (runs / rid / "review.json").exists()


def test_edge_values_are_accepted(env):
    c, runs, rid = env
    assert post(c, rid, report_photo="a", status="accepted", note="x" * 2000).status_code == 200
    assert post(c, rid, report_photo="a", status="wrong_match", match="none").status_code == 200
    assert post(c, rid, report_photo="b", status="wrong_match").status_code == 200  # wrong, and no new pick


def test_run_that_is_not_done_unknown_or_without_results(env):
    c, runs, rid = env
    make_run(runs, "busy", state="running")
    assert c.get("/api/runs/busy/review").status_code == 409
    assert c.get("/api/runs/busy/export.csv").status_code == 409
    assert post(c, "busy", report_photo="a", status="accepted").status_code == 409
    assert not (runs / "busy" / "review.json").exists()
    assert c.get("/api/runs/nope/review").status_code == 404
    assert post(c, "nope", report_photo="a", status="accepted").status_code == 404
    (runs / rid / "results.json").unlink()
    assert c.get(f"/api/runs/{rid}/review").status_code == 409


def test_foreign_origin_and_host_cannot_post_a_review(env):
    c, runs, rid = env
    body = {"report_photo": "a", "status": "accepted"}
    assert c.post(f"/api/runs/{rid}/review", json=body, headers={"Origin": "http://evil.example"}).status_code == 403
    assert c.post(f"/api/runs/{rid}/review", json=body, headers={"Host": "evil.example"}).status_code == 403
    assert c.get(f"/api/runs/{rid}/export.csv", headers={"Origin": "http://evil.example"}).status_code == 403
    assert not (runs / rid / "review.json").exists()
    assert c.post(f"/api/runs/{rid}/review", json=body, headers={"Origin": "http://localhost"}).status_code == 200


def test_csv_export_has_one_row_per_replaced_photo_and_guards_formulas(env):
    c, runs, rid = env
    post(c, rid, report_photo="a", status="wrong_match", match="b", note="+1 = bad\nsecond line, with comma")
    res = c.get(f"/api/runs/{rid}/export.csv")
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/csv")
    assert res.headers["content-disposition"].startswith("attachment;") and ".csv" in res.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(res.content.decode("utf-8-sig"))))
    assert [r["report photo"] for r in rows] == ["a", "b"]
    a, b = rows
    assert a["item"] == "'=HYPERLINK(\"http://evil\")"               # a formula in the PDF's text stays text
    assert a["note"] == "'+1 = bad\nsecond line, with comma"         # and so does one typed by the reviewer
    assert a["review"] == "wrong_match" and a["re-picked match"] == "b" and a["reviewed at"]
    assert a["AI verdict"] == "same" and a["AI same item"] == "yes" and a["needs review because"] == "AI says same; close"
    assert a["old image"] == "report_photos/a.jpg" and a["new photo"] == "x.jpg" and a["match score"] == "0.9" and a["pages"] == "1"
    assert b["AI reason"] == "boom" and b["review"] == "" and b["reviewer verdict"] == ""


def test_csv_cell_guard():
    cells = ["=1", "+1", "-1", "@a", "\tx", "\rx", "ok", "", None, 0.5, -0.5]
    assert [app_mod.csv_cell(x) for x in cells] == ["'=1", "'+1", "'-1", "'@a", "'\tx", "'\rx", "ok", "", "", 0.5, -0.5]
