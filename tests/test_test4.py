"""Test 4 harness (scripts/test4.py): T, the arms' requests, the best-arm rule, AUROC and the spend cap. No network, no models."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import test4  # noqa: E402

T = 0.3


def pair_and_maps(hot=True):
    p = test4.test3b.all_pairs()[1]
    raw = np.full((37, 37), 0.1, np.float32)
    if hot:
        raw[2:6, 2:6], raw[20:23, 30:34], raw[30:33, 5:9] = 1.0, 0.8, 0.6  # three blocks above T
    old, new = Image.new("RGB", (740, 740), (90, 90, 90)), Image.new("RGB", (740, 740), (120, 120, 120))
    return p, {"warped": old, "new": new, "raw": raw}


def test_best_arm_ties_go_to_the_simpler_arm():
    assert test4.best_arm({"A1": 90, "A2": 90, "A4": 90}) == "A1"
    assert test4.best_arm({"A1": 88, "A2": 90, "A4": 90}) == "A2"
    assert test4.best_arm({"A1": 88, "A2": 90, "A4": 92}) == "A4"


def test_auroc():
    assert test4.auroc(np.array([2.0, 3.0]), np.array([0.0, 1.0])) == 1
    assert test4.auroc(np.array([1.0, 1.0]), np.array([1.0, 1.0])) == 0.5
    assert test4.auroc(np.array([[0.0, 1.0]]), np.array([[2.0, 3.0]]))[0] == 0


def test_t_is_the_95th_percentile_of_the_same_pairs_highest_patch():
    rows = [{"category": "same", "max_raw": float(i)} for i in range(25)] + [{"category": "severe", "max_raw": 99.0}]  # only "same" counts
    assert test4.threshold(rows) == pytest.approx(22.8)
    hot = {"raw": np.zeros((37, 37), np.float32), "size": (370, 370), "category": "minor"}
    hot["raw"][10:12, 10:12] = 1.0
    cold = {"raw": np.full((37, 37), 0.2, np.float32), "size": (370, 370), "category": "same"}
    test4.add_regions([hot, cold], 0.5)
    assert hot["n_regions"] == 1 and hot["boxes"][0][:2] < (100, 100) and cold["n_regions"] == 0 and cold["boxes"] == []


def test_a1_is_test3b_with_the_warped_photo_and_a2_adds_close_ups_of_the_regions():
    p, d = pair_and_maps()
    images, labels, prompt = test4.request("A1", p, d, T)
    assert len(images) == 2 and labels == test4.test3.LABELS and prompt == p["prompt"]

    images, labels, prompt = test4.request("A2", p, d, T)
    assert len(images) == 8 and labels[2:6] == ["Area 1, Photo 1:", "Area 1, Photo 2:", "Area 2, Photo 1:", "Area 2, Photo 2:"]
    assert all(max(im.size) == 512 for im in images[2:])  # close-ups enlarged (or shrunk) to 512 px on the long side
    assert prompt.index("Area 1 to Area 3") < prompt.index("Work in this order:")
    assert prompt.replace(test4.LINE_A2.format(k=3) + "\n\n", "") == p["prompt"]  # nothing else changed
    assert len(test4.request("A2", p, d, 0.7)[0]) == 6  # a higher T keeps two regions


def test_a2_without_a_region_is_the_a1_request():
    p, d = pair_and_maps(hot=False)
    assert test4.request("A2", p, d, T)[1:] == test4.request("A1", p, d, T)[1:] and len(test4.request("A2", p, d, T)[0]) == 2
    p, d = pair_and_maps()
    assert test4.request("A2", p, d, 5.0)[2] == p["prompt"]  # nothing above T


def test_a4_cuts_both_photos_into_four_quarters_with_no_change_map():
    p, d = pair_and_maps(hot=False)  # no regions needed
    d["warped"], d["new"] = Image.new("RGB", (601, 801), (10, 10, 10)), Image.new("RGB", (601, 801), (200, 200, 200))
    images, labels, prompt = test4.request("A4", p, d, T)
    assert len(images) == 10 and labels[2:6] == ["Quarter 1 (top left), Photo 1:", "Quarter 1 (top left), Photo 2:", "Quarter 2 (top right), Photo 1:", "Quarter 2 (top right), Photo 2:"]
    assert labels[-2:] == ["Quarter 4 (bottom right), Photo 1:", "Quarter 4 (bottom right), Photo 2:"]
    assert all(max(im.size) == 768 for im in images[2:]) and images[2].getpixel((5, 5)) == (10, 10, 10) and images[3].getpixel((5, 5)) == (200, 200, 200)
    assert prompt.replace(test4.LINE_A4 + "\n\n", "") == p["prompt"] and prompt.index("Check every quarter.") < prompt.index("Work in this order:")


def test_ask_stops_at_the_cap_before_calling():
    with pytest.raises(SystemExit):
        test4.make_ask("A1", [test4.CAP], T)({})


def test_a_refused_request_is_scored_wrong_after_one_retry(monkeypatch):
    import httpx
    import openai
    calls = []

    def refuse(*a, **k):
        calls.append(1)
        raise openai.BadRequestError("content safety", response=httpx.Response(400, request=httpx.Request("POST", "http://x")), body=None)
    monkeypatch.setattr(test4.llm, "ask_json", refuse)
    p, _ = pair_and_maps()
    monkeypatch.setattr(test4, "prepare", lambda p: pair_and_maps()[1])
    rec = test4.test3.ask_twice(test4.make_ask("A1", [0.0], T), p)
    assert rec["verdict"] is None and rec["calls"] == 2 and len(calls) == 2
