"""Unit tests for Test 5 selective-prediction math, tie handling, spend cap, and caching (no API or Ollama calls)."""
import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import test5  # noqa: E402


def _ans(v, same="yes"):
    return {"verdict": v, "same_item": same}


def test_summarize_votes_unanimous_split_tied_and_invalid():
    # 5/5 unanimous worse
    r = test5.summarize_votes([_ans("worse")] * 5, "worse")
    assert r["majority"] == "worse" and r["top_count"] == 5 and r["agreement"] == 1.0
    assert not r["tied"] and r["right"] and r["flag_same_pass"] and r["entropy"] == 0.0

    # 3-2 vs 3-1-1: same agreement (0.6) but 3-2 has lower entropy -> higher rank_key
    r32 = test5.summarize_votes([_ans("worse")] * 3 + [_ans("same")] * 2, "worse")
    r311 = test5.summarize_votes([_ans("worse")] * 3 + [_ans("same"), _ans("repaired")], "worse")
    assert r32["agreement"] == r311["agreement"] == 0.6
    assert r32["rank_key"] > r311["rank_key"]

    # 2-2-1 tie -> tied=True, majority=None, right=False, flag_same_pass=False
    rt = test5.summarize_votes([_ans("worse")] * 2 + [_ans("same")] * 2 + [_ans("repaired")], "worse")
    assert rt["tied"] and rt["majority"] is None and not rt["right"] and not rt["flag_same_pass"]

    # Invalid answers do not agree with each other (3 invalid + 2 worse -> majority worse, agreement 2/5)
    ri = test5.summarize_votes([_ans(None), _ans(None), _ans(None), _ans("worse"), _ans("worse")], "worse")
    assert ri["majority"] == "worse" and ri["top_count"] == 2 and ri["agreement"] == 0.4 and not ri["tied"]

    # flag_same_pass is False for "same" verdicts and when a winning vote has same_item != yes
    rs = test5.summarize_votes([_ans("same")] * 5, "same")
    assert rs["right"] and not rs["flag_same_pass"]
    rno = test5.summarize_votes([_ans("worse", "yes")] * 4 + [_ans("worse", "unsure")], "worse")
    assert not rno["same_item_ok"] and not rno["flag_same_pass"]


def test_risk_coverage_aurc_exact_and_oracle():
    # Perfect separation: 2 right at high rank, 2 wrong at low rank -> AURC == Oracle AURC
    rows = [
        {"rank_key": (1, 1.0, 0.0), "right": True},
        {"rank_key": (1, 1.0, 0.0), "right": True},
        {"rank_key": (1, 0.6, -1.0), "right": False},
        {"rank_key": (1, 0.6, -1.0), "right": False},
    ]
    rc = test5.risk_coverage_curve(rows)
    expected_oracle = (0.0 + 0.0 + 1 / 3 + 2 / 4) / 4
    assert math.isclose(rc["aurc"], expected_oracle, rel_tol=1e-9)
    assert math.isclose(rc["oracle_aurc"], expected_oracle, rel_tol=1e-9)
    assert math.isclose(rc["base_risk"], 0.5, rel_tol=1e-9)

    # All tied (random baseline): AURC == base_risk == 0.5
    tied_rows = [{"rank_key": (1, 1.0, 0.0), "right": b} for b in (True, False, True, False)]
    rc2 = test5.risk_coverage_curve(tied_rows)
    assert math.isclose(rc2["aurc"], 0.5, rel_tol=1e-9)


def test_policy_table_and_best_coverage():
    rows = [
        {"id": "a", "category": "severe", **test5.summarize_votes([_ans("worse")] * 5, "worse")},
        {"id": "b", "category": "repaired", **test5.summarize_votes([_ans("repaired")] * 5, "repaired")},
        {"id": "c", "category": "minor", **test5.summarize_votes([_ans("same")] * 5, "worse")},  # confident miss on same
        {"id": "d", "category": "minor", **test5.summarize_votes([_ans("worse")] * 3 + [_ans("same")] * 2, "worse")},
    ]
    pt = test5.policy_table(rows, k=5)
    # agree 5/5 keeps a, b, c -> 1 error out of 3 (33.3% risk)
    a5 = next(op for pol, lbl, op in pt if pol == "agree" and lbl == "5/5")
    assert a5["n"] == 3 and a5["errors"] == 1
    # agree+flag_same non-same & >=3/5 keeps a, b, d -> 0 errors out of 3 (75% cov, 0% risk)
    best5 = test5.best_coverage_at_risk(pt, 0.05)
    assert best5 is not None and best5[2]["n"] == 3 and best5[2]["risk"] == 0.0


def test_luna_spend_cap_and_caching(tmp_path):
    todo = [{"key": f"p{i}|minor", "id": f"p{i}", "category": "minor", "expected": "worse"} for i in range(4)]
    calls = []

    def fake_ask(p):
        calls.append(p["key"])
        # $0.05 per call -> cap $0.08 stops after 2 calls
        return {"verdict": "worse", "same_item": "yes", "reason": "ok",
                "_usage": {"tokens_in": 0, "tokens_out": 100_000, "seconds": 0.1}}

    with pytest.raises(SystemExit):
        test5.run_luna(todo, runs_to_do=(2,), cache=tmp_path, cap=0.08, workers=1, ask_fn=fake_ask)
    assert len(calls) == 2
    saved = json.loads((tmp_path / "luna" / "run_2.json").read_text(encoding="utf-8"))
    assert len(saved) == 2

    # Re-running with a higher cap makes only the remaining 2 calls
    test5.run_luna(todo, runs_to_do=(2,), cache=tmp_path, cap=1.00, workers=1, ask_fn=fake_ask)
    assert len(calls) == 4
    saved2 = json.loads((tmp_path / "luna" / "run_2.json").read_text(encoding="utf-8"))
    assert len(saved2) == 4

