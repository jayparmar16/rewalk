"""Test 3 harness: the pairs, the retry, the cache, scoring and the cost cap, with a fake model (no network)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import test3  # noqa: E402


def test_pairs_are_the_100_with_report_context():
    todo = test3.pairs()
    assert len(todo) == 100 and {p["category"] for p in todo} == set(test3.CATS)
    assert sum(p["expected"] == "worse" for p in todo) == 75
    p = todo[0]
    assert "Deficiency noted in the old report:" in p["prompt"] and p["old"].exists() and p["new"].exists()


def fake(answer):
    return lambda p: {**answer, "_usage": {"tokens_in": 1000, "tokens_out": 200, "seconds": 1.0}}


def test_retry_then_wrong():
    bad = test3.ask_twice(fake({"verdict": "nope"}), {})
    assert bad["verdict"] is None and bad["calls"] == 2 and bad["usage"]["tokens_in"] == 2000
    good = test3.ask_twice(fake({"verdict": "worse", "same_item": "yes", "reason": "r"}), {})
    assert good["verdict"] == "worse" and good["calls"] == 1


def test_run_cache_score_and_cap(tmp_path):
    todo = test3.pairs()[:8]  # 2 photos x 4 categories
    calls = []
    def ask(p):
        calls.append(p["key"])
        return {"verdict": "worse", "same_item": "yes", "reason": "r", "_usage": {"tokens_in": 1000, "tokens_out": 200, "seconds": 1.0}}
    runs = test3.run_model("luna_high", 2, todo, ask=ask, cache=tmp_path, spent=[0.0])
    assert len(calls) == 16
    test3.run_model("luna_high", 2, todo, ask=ask, cache=tmp_path, spent=[0.0])
    assert len(calls) == 16  # all cached
    per_run, agree = test3.score(todo, runs)
    assert per_run[0]["right"] == {"minor": 2, "moderate": 2, "severe": 2, "repaired": 0} and agree == 8
    with pytest.raises(SystemExit):
        test3.run_model("luna_default", 1, todo, ask=ask, cache=tmp_path / "x", spent=[5.0])
