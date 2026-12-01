"""Test 1f's pure functions (scripts/test1f.py) with fakes: no models, no photos. Own report left out, the new negatives, the cutoff rule, the decision rule."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import numpy as np  # noqa: E402
import pytest  # noqa: E402

import test1  # noqa: E402
import test1f  # noqa: E402


def test_own_report_is_left_out():
    pdfs = ["A", "A", "B", "C"]
    ids = ["a1", "a2", "b1", "c1"]
    sims = np.array([[0.9, 0.5, 0.4, 0.1],   # a negative from report A: its best photo is in its own report
                     [0.9, 0.5, 0.4, 0.1]])  # a real photo (no report to leave out)
    assert test1f.top1(sims, ids) == [("a1", pytest.approx(0.9)), ("a1", pytest.approx(0.9))]  # Test 1b's way: nothing left out
    mask = test1f.own_report_mask(pdfs, ["A", ""])
    assert mask.tolist() == [[True, True, False, False], [False] * 4]
    left_out = test1f.top1(sims, ids, mask)
    assert left_out == [("b1", pytest.approx(0.4)), ("a1", pytest.approx(0.9))]  # the negative now finds the next best photo; the real photo is untouched


def test_new_negatives_are_deterministic_and_never_one_of_the_20():
    pool = [f"d{i % 4}/p{i:03d}.jpeg" for i in range(300)]
    old = random.Random(0).sample(pool, 20)
    new = test1f.new_negatives(pool, old)
    assert len(new) == 40 == len(set(new)) and not set(new) & set(old)
    assert new == test1f.new_negatives(pool, old)
    assert new == random.Random(1).sample([p for p in pool if p not in set(old)], 40)  # the rule's recipe, word for word


def test_new_negatives_from_the_real_pool():
    pool = test1.negative_pool()
    if not pool:
        pytest.skip("data/old_photos is not here")
    old = test1.choose_negatives()
    new = test1f.new_negatives(pool, old)
    assert len(old) == 20 and len(new) == 40 and not set(new) & set(old)
    assert not {p.parent.name for p in new} & test1.NEG_SKIP  # never from Meridian or Payne
    assert old == test1.choose_negatives()  # extracting the pool did not change Test 1's 20


def q(score, hit, acceptable):
    """A fake query: its top 1 is `hit` with `score`; acceptable is a set (a real photo) or None (a decoy or negative)."""
    return {"g": (hit, score), "acceptable": acceptable}


def test_cutoff_rule_and_what_leaving_the_own_report_out_does():
    real = [q(0.5, "r", {"r"}), q(0.3, "r", {"r"}), q(0.26, "r", {"r"})]
    decoy = [q(0.1, "x", None)]
    # two negatives find another photo of their own report (0.28, 0.27): the best cutoff has to sit above them, and costs the real photo at 0.26
    assert test1f.cutoff_of(real + decoy + [q(0.28, "x", None), q(0.27, "x", None)], "g") == 0.29
    # with the own report out they find nothing alike (0.05, 0.04): the tied range runs from the decoy (0.1) to the weakest real photo (0.26), midpoint 0.18
    assert test1f.cutoff_of(real + decoy + [q(0.05, "x", None), q(0.04, "x", None)], "g") == 0.18
    # right at a cutoff: a real photo needs its right #1 at or above it; a decoy or negative needs "no match"
    assert test1f.right_at(real[2], "g", 0.18) and not test1f.right_at(real[2], "g", 0.29)
    assert not test1f.right_at(q(0.28, "x", None), "g", 0.18) and test1f.right_at(q(0.28, "x", None), "g", 0.29)
    assert not test1f.right_at(q(0.9, "wrong", {"r"}), "g", 0.1)  # a wrong #1 is wrong at any cutoff


def test_decision_rule_needs_more_right_and_a_tie_keeps_the_app_cutoff():
    assert test1f.decide(195, 197) == "new"
    assert test1f.decide(197, 195) == "app"
    assert test1f.decide(196, 196) == "app"  # a tie keeps 0.1889
    assert test1f.APP == 0.1889 and test1f.T1B == 0.2801
