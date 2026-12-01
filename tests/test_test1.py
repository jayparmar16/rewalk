"""The scoring rules of Test 1 (scripts/test1.py), with fake numbers: no models, no API."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pytest  # noqa: E402
import test1  # noqa: E402
from test1 import best_cutoff, is_right, pick_with_cutoff  # noqa: E402


def test_is_right():
    acc = {"a", "a_copy"}  # a near-duplicate group: either id is right
    assert is_right("a", acc) and is_right("a_copy", acc)
    assert not is_right("b", acc)
    assert not is_right(None, acc)  # "no match" for a real photo is wrong
    assert is_right(None, None)     # a decoy or negative should end as "no match"
    assert not is_right("a", None)


def test_pick_with_cutoff():
    assert pick_with_cutoff("a", 0.5, 0.5) == "a"  # at the cutoff is kept
    assert pick_with_cutoff("a", 0.49, 0.5) is None


def test_cutoff_most_right_picks_and_midpoint_of_tie():
    acc = {"a"}
    # real, right top 1 at 0.9 and 0.8; real, wrong top 1 at 0.7 (never right); decoys at 0.3 and 0.2
    rows = [(0.9, "a", acc), (0.8, "a", acc), (0.7, "x", acc), (0.3, "a", None), (0.2, "a", None)]
    # every c in (0.3, 0.8] gives 4 right picks, so the tied range is (0.3, 0.8] and the midpoint is 0.55
    assert best_cutoff(rows) == 0.55


def test_cutoff_with_two_separate_tied_ranges_takes_the_wider():
    acc = {"a"}
    rows = [(0.9, "a", acc), (0.8, "a", acc), (0.6, "a", None), (0.5, "a", acc), (0.1, "a", None)]
    # 4 right picks for c in (0.6, 0.8] (width 0.2) and for c in (0.1, 0.5] (width 0.4); the wider one wins
    assert best_cutoff(rows) == 0.3


def test_cutoff_with_no_decoys_keeps_everything():
    acc = {"a"}
    assert best_cutoff([(0.9, "a", acc), (0.5, "a", acc)]) <= 0.5  # open range: uses its finite end


def test_missing_cached_vlm_answer_stops_unless_allow_api(tmp_path, monkeypatch):
    monkeypatch.setattr(test1, "CACHE", tmp_path)
    monkeypatch.setattr(test1, "ALLOW_API", False)
    monkeypatch.setattr(test1.llm, "ask_json", lambda *a: pytest.fail("the API was called"))
    with pytest.raises(SystemExit, match="allow-api"):
        test1.vlm_picks([{"key": "q"}], {"q": ["a"]}, {"q": None}, {"a": None})
