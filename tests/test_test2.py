"""The scoring rules and the call budget of Test 2 (scripts/test2.py), with fake rows and a fake ask: no models, no API."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import test2  # noqa: E402
from test2 import Budget, CapReached, balanced_accuracy, baseline, consistency, e2e_right, majority, noticed, verdict_right  # noqa: E402


def row(expected="worse", verdict="worse", real=True, match_right=True, pick="p1", same_item="yes"):
    return {"expected": expected, "verdict": verdict, "real": real, "match_right": match_right, "pick": pick, "same_item": same_item}


def test_verdict_right():
    assert verdict_right(row())
    assert not verdict_right(row(verdict="cant_tell"))             # cant_tell is wrong
    assert not verdict_right(row(verdict="error"))
    assert not verdict_right(row(match_right=False))               # a wrong match is not scored as a right verdict
    assert not verdict_right(row(expected="decoy", real=False, verdict="decoy"))


def test_balanced_accuracy_and_baseline():
    # 4 same (3 right), 2 worse (1 right), 2 repaired (0 right, one called cant_tell)
    pairs = [("same", "same")] * 3 + [("same", "worse")] + [("worse", "worse"), ("worse", "same")] + [("repaired", "same"), ("repaired", "cant_tell")]
    assert test2.accuracy(pairs) == 4 / 8
    assert balanced_accuracy(pairs) == pytest.approx((3 / 4 + 1 / 2 + 0) / 3)
    acc, bal = baseline(pairs)
    assert acc == 4 / 8 and bal == pytest.approx(1 / 3)           # the share of "same", and 1/3 when all three classes occur
    assert balanced_accuracy([("worse", "worse"), ("worse", "same")]) == 0.5  # only the classes that occur count


def test_majority_and_consistency():
    assert majority(["same", "same", "worse"]) == "same"
    assert majority(["same", "worse", "repaired"]) is None        # a 3-way split has no majority
    runs = {"a": ("same", ["same"] * 3),
            "b": ("worse", ["worse", "worse", "same"]),
            "c": ("repaired", ["same", "worse", "repaired"])}     # split: the majority is wrong, even though one run was right
    agree, maj = consistency(runs)
    assert agree == 1 / 3 and maj == 2 / 3


def test_noticed():
    assert noticed({"same_item": "no", "verdict": "cant_tell"})
    assert noticed({"same_item": "unsure", "verdict": "same"})
    assert noticed({"same_item": "yes", "verdict": "cant_tell"})
    assert not noticed({"same_item": "yes", "verdict": "worse"})


def test_end_to_end_rule():
    assert e2e_right(row())
    assert not e2e_right(row(match_right=False))
    assert e2e_right(row(expected="decoy", real=False, pick=None, same_item="", verdict="none"))   # decoy: no match is right
    assert e2e_right(row(expected="decoy", real=False, pick="p1", same_item="unsure"))
    assert not e2e_right(row(expected="decoy", real=False, pick="p1", same_item="yes"))


def test_budget_counts_retries_and_stops_at_the_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(test2.time, "sleep", lambda s: None)
    monkeypatch.setattr(test2, "CAP", 5)
    fails = iter([True, True, False] + [False] * 10)

    def ask(prompt, images, schema):
        if next(fails):
            raise RuntimeError("boom")
        return {"x": 1, "_usage": {"tokens_in": 10, "tokens_out": 5, "seconds": 0.1}}
    b = Budget(tmp_path / "meta.json", ask)
    assert b.ask("p", [], {})["x"] == 1                            # 2 failures, then success: 3 calls, 2 retries
    assert (b.m["calls"], b.m["api_retries"], b.m["tokens_in"]) == (3, 2, 10)
    b.ask("p", [], {})
    b.ask("p", [], {})
    with pytest.raises(CapReached):
        b.ask("p", [], {})                                         # the 6th call is refused
    assert b.m["calls"] == 5
    assert Budget(tmp_path / "meta.json", ask).m["calls"] == 5     # saved on disk
    b2 = Budget(tmp_path / "m2.json", lambda *a: (_ for _ in ()).throw(RuntimeError("down")))
    with pytest.raises(RuntimeError):
        b2.ask("p", [], {})
    assert b2.m["calls"] == 3                                      # first try + 2 retries, then it gives up


def test_local_model_paths_and_settings_and_luna_paths_unchanged(monkeypatch):
    root = test2.ROOT
    assert test2.paths_for(None) == (root / "runs" / "test2" / "luna", root / "results" / "test2")
    assert test2.paths_for("qwen3.5:4b") == (root / "runs" / "test2" / "qwen3.5-4b", root / "results" / "test2_qwen3.5-4b")
    assert test2.paths_for("hf.co/a/b:Q4") == (root / "runs" / "test2" / "hf.co-a-b-Q4", root / "results" / "test2_hf.co-a-b-Q4")
    for name in ("LUNA", "OUT", "LOCAL", "CAP", "WORKERS", "PRICE_IN", "PRICE_OUT"):
        monkeypatch.setattr(test2, name, getattr(test2, name))  # restored after the test
    luna = (test2.LUNA, test2.OUT, test2.CAP, test2.WORKERS, test2.PRICE_IN, test2.PRICE_OUT)
    test2.configure(None)  # Luna: nothing changes
    assert (test2.LUNA, test2.OUT, test2.CAP, test2.WORKERS, test2.PRICE_IN, test2.PRICE_OUT) == luna == (root / "runs" / "test2" / "luna", root / "results" / "test2", 950, 8, 0.10, 0.50)
    test2.configure("qwen3.5:4b")
    assert (test2.LUNA, test2.OUT, test2.CAP, test2.WORKERS, test2.PRICE_IN, test2.PRICE_OUT) == (
        root / "runs" / "test2" / "qwen3.5-4b", root / "results" / "test2_qwen3.5-4b", test2.LOCAL_CAP, 1, 0, 0)
    assert test2.dollars(1000, 1000) == 0 and test2.LOCAL_CAP > 950


def test_only_luna_needs_allow_api():
    assert test2.api_blocked(None, False) and not test2.api_blocked(None, True)
    assert not test2.api_blocked("qwen3.5:4b", False)
