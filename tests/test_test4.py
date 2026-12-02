"""Test 4 harness (scripts/test4.py): the arms' requests, the best-arm rule, AUROC and the spend cap. No network, no models."""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import test4  # noqa: E402


def pair_and_maps(hot=True):
    p = test4.test3b.all_pairs()[1]
    raw = np.zeros((37, 37), np.float32)
    if hot:
        raw[2:6, 2:6], raw[20:23, 30:34], raw[30:33, 5:9] = 1.0, 0.8, 0.6  # three blocks
    old, new = Image.new("RGB", (740, 740), (90, 90, 90)), Image.new("RGB", (740, 740), (120, 120, 120))
    return p, {"warped": old, "new": new, "raw": raw}


def test_best_arm_ties_go_to_the_simpler_arm():
    assert test4.best_arm({"A1": 90, "A2": 90, "A3": 90}) == "A1"
    assert test4.best_arm({"A1": 88, "A2": 90, "A3": 90}) == "A3"
    assert test4.best_arm({"A1": 88, "A2": 92, "A3": 90}) == "A2"


def test_auroc():
    assert test4.auroc(np.array([2.0, 3.0]), np.array([0.0, 1.0])) == 1
    assert test4.auroc(np.array([1.0, 1.0]), np.array([1.0, 1.0])) == 0.5
    assert test4.auroc(np.array([[0.0, 1.0]]), np.array([[2.0, 3.0]]))[0] == 0


def test_a1_is_test3b_with_the_warped_photo_and_a2_a3_add_one_line_each():
    p, d = pair_and_maps()
    images, labels, prompt = test4.request("A1", p, d)
    assert len(images) == 2 and labels == test4.test3.LABELS and prompt == p["prompt"]

    images, labels, prompt = test4.request("A2", p, d)
    assert len(images) == 8 and labels[2:6] == ["Area 1, Photo 1:", "Area 1, Photo 2:", "Area 2, Photo 1:", "Area 2, Photo 2:"]
    assert all(max(im.size) == 512 for im in images[2:])  # close-ups enlarged (or shrunk) to 512 px on the long side
    assert test4.LINE_A2.format(k=3) in prompt and prompt.index("Area 1 to Area 3") < prompt.index("Work in this order:")
    assert prompt.replace(test4.LINE_A2.format(k=3) + "\n\n", "") == p["prompt"]  # nothing else changed

    images, labels, prompt = test4.request("A3", p, d)
    assert len(images) == 2 and labels == test4.test3.LABELS and images[0].size == d["new"].size
    assert np.any((np.asarray(images[1]) == [255, 0, 0]).all(-1)) and prompt.replace(test4.LINE_A3 + "\n\n", "") == p["prompt"]


def test_a_flat_map_sends_the_a1_request():
    p, d = pair_and_maps(hot=False)
    for arm in ("A2", "A3"):
        images, labels, prompt = test4.request(arm, p, d)
        assert len(images) == 2 and prompt == p["prompt"]


def test_ask_stops_at_the_cap_before_calling():
    with pytest.raises(SystemExit):
        test4.make_ask("A1", [test4.CAP])({})
