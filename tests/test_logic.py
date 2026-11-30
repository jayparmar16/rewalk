import pytest
from conftest import noise, save_jpg

from rewalk import match, photos, verdict


def test_date_set_aside_rules(tmp_path):
    save_jpg(noise(1), tmp_path / "new.jpg", "2020:02:01 10:00:00")
    save_jpg(noise(2), tmp_path / "same_day.jpg", "2020:01:15 08:00:00")
    save_jpg(noise(3), tmp_path / "old.jpg", "2019:12:31 10:00:00")
    save_jpg(noise(4), tmp_path / "nodate.jpg")
    (tmp_path / "notes.txt").write_text("not a photo")
    usable, aside = photos.read_photos(tmp_path, "2020-01-15")
    assert [p["name"] for p in usable] == ["new.jpg", "same_day.jpg"]
    assert {p["name"]: p["reason"] for p in aside} == {"old.jpg": "older than report", "nodate.jpg": "needs a date"}


def test_newest_wins_and_ties_go_to_the_better_score():
    ms = [
        {"name": "a", "report": 0, "date": "2026-11-14T12:00:00", "score": 0.7},
        {"name": "b", "report": 0, "date": "2026-11-14T12:00:00", "score": 0.9},   # same date, better score
        {"name": "c", "report": 1, "date": "2026-11-13T12:00:00", "score": 0.99},  # older...
        {"name": "d", "report": 1, "date": "2026-11-14T12:00:00", "score": 0.5},   # ...so the newer one wins
    ]
    winners, losers = match.newest_wins(ms)
    assert {k: v["name"] for k, v in winners.items()} == {0: "b", 1: "d"}
    assert sorted(m["name"] for m in losers) == ["a", "c"]


def test_verdict_validation():
    good = {"same_item": "yes", "verdict": "worse", "reason": "new crack", "_usage": {"seconds": 1}}
    assert verdict.check(good) == {"same_item": "yes", "verdict": "worse", "reason": "new crack", "usage": {"seconds": 1}}
    for bad in ({**good, "verdict": "ruined"}, {**good, "same_item": "maybe"}, {**good, "reason": " "}, {"verdict": "same"}, "same"):
        with pytest.raises(ValueError):
            verdict.check(bad)


def test_verdict_retries_once():
    answers = iter([{"same_item": "yes"}, {"same_item": "no", "verdict": "cant_tell", "reason": "different place"}])
    out = verdict.get_verdict(lambda *a: next(answers), None, None, "text")
    assert out["verdict"] == "cant_tell"
