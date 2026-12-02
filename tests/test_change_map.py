"""The change map (rewalk/change_map.py) on synthetic images: no network, no models. The matcher and the DINOv2 features are faked."""
import cv2
import numpy as np
import pytest
from PIL import Image

from rewalk import change_map as cm

W = H = 370  # 37 x 37 patches of 10 px


def texture(seed, size=(W, H)):
    return Image.fromarray(np.random.default_rng(seed).integers(0, 255, (size[1], size[0], 3), dtype=np.uint8))


def fake_features(im):
    """One unit vector per patch: the patch's mean colour, centred (so unrelated textures are unrelated)."""
    v = cv2.resize(np.asarray(im.convert("RGB"), np.float32), (37, 37), interpolation=cv2.INTER_AREA) - 127.5
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-6)


def points(n=100, shift=(0, 0), flip=False):
    p0 = np.random.default_rng(0).uniform(20, W - 20, (n, 2)).astype(np.float32)
    p1 = p0 + np.float32(shift)
    if flip:
        p1 = np.stack([W - p0[:, 0], p0[:, 1]], 1)
    return p0, p1


@pytest.fixture(autouse=True)
def fake_models(monkeypatch):
    monkeypatch.setattr(cm, "_features", fake_features)
    monkeypatch.setattr(cm, "_match", lambda a, b: points())


def test_pasted_square_is_the_top_region():
    old = texture(1)
    new = old.copy()
    new.paste(texture(2, (110, 110)), (150, 120))
    warped, info = cm.align(old, new)
    assert info["used_homography"] and info["inliers"] == 100
    top = cm.regions(cm.raw_map(warped, new, info["valid"]), new.size, 0.3)[0]
    x0, y0, x1, y1 = top["box"]
    assert 150 <= (x0 + x1) / 2 <= 260 and 120 <= (y0 + y1) / 2 <= 230  # its centre is inside the square
    assert top["score"] > 0.5


def test_identical_images_give_no_strong_region():
    im = texture(3)
    warped, info = cm.align(im, im)
    raw = cm.raw_map(warped, im, info["valid"])
    assert np.nanmax(raw) < 1e-3 and cm.regions(raw, im.size, 0.3) == []
    assert np.all(cm.scale(raw) == 0)  # a flat map scales to zeros, not to noise


def test_few_matches_fall_back_to_the_enlarged_old_photo(monkeypatch):
    monkeypatch.setattr(cm, "_match", lambda a, b: tuple(p[:10] for p in points()))  # 10 matches, under the 15 needed
    old, new = texture(4, (100, 100)), texture(5)
    warped, info = cm.align(old, new)
    assert not info["used_homography"] and info["inliers"] < cm.MIN_INLIERS
    assert warped.size == new.size and info["valid"].all()
    assert np.array_equal(np.asarray(warped), np.asarray(old.resize(new.size, Image.LANCZOS)))


def test_a_flipped_homography_is_degenerate(monkeypatch):
    monkeypatch.setattr(cm, "_match", lambda a, b: points(flip=True))  # a mirror image fits 100 points but is not a camera move
    _, info = cm.align(texture(6), texture(7))
    assert not info["used_homography"]


def test_a_warp_that_covers_too_little_is_degenerate(monkeypatch):
    p0 = points()[0]
    monkeypatch.setattr(cm, "_match", lambda a, b: (p0, p0 * 0.6 + 40))  # 100 consistent matches, but the old frame lands on 36% of the new one
    _, info = cm.align(texture(6), texture(7))
    assert info["inliers"] == 100 and not info["used_homography"] and info["valid"].all()


def test_a_shifted_photo_is_warped_back(monkeypatch):
    new = texture(8)
    old = Image.fromarray(np.roll(np.asarray(new), (-7, -12), axis=(0, 1)))  # old content sits 12 px left and 7 px up of new's
    monkeypatch.setattr(cm, "_match", lambda a, b: points(shift=(12, 7)))
    warped, info = cm.align(old, new)
    assert info["used_homography"] and not info["valid"].all()
    inside = np.zeros(info["valid"].shape, bool)
    inside[20:-20, 20:-20] = True
    assert np.abs(np.asarray(warped, int) - np.asarray(new, int))[inside].max() <= 1
    m = cm.change_map(warped, new, info["valid"])
    assert np.isnan(m[:, 0]).all() and np.isnan(m[0]).all() and not np.isnan(m[2:-2, 2:-2]).any()  # outside the warp is ignored


def test_boxes_stay_inside_the_image_and_are_ranked():
    m = np.zeros((37, 37), np.float32)
    m[:3, :3] = 1.0           # corner block, top-left
    m[-3:, -4:] = 0.8         # corner block, bottom-right
    m[18:21, 18:21] = 0.6
    m[30, 2:20] = 0.9         # a thin line: no 2 x 2 block, never a region
    m[10:12, 28:30] = 0.5     # a 2 x 2 block (the smallest allowed)
    boxes = cm.regions(m, (300, 200), 0.0)
    assert [round(r["score"], 1) for r in boxes] == [1.0, 0.8, 0.6]  # ranked by mean score, top 3
    for r in boxes:
        x0, y0, x1, y1 = r["box"]
        assert 0 <= x0 < x1 <= 300 and 0 <= y0 < y1 <= 200
    assert boxes[0]["box"][:2] == (0, 0)
    x0, y0, x1, y1 = boxes[2]["box"]  # the middle block: 3 patches of 8.1 x 5.4 px, padded 15% each side
    assert x0 == round(18 * 300 / 37 - 0.15 * 3 * 300 / 37) and y1 == round(21 * 200 / 37 + 0.15 * 3 * 200 / 37)
    assert len(cm.regions(m, (300, 200), 0.0, k=5)) == 4
    assert [round(r["score"], 1) for r in cm.regions(m, (300, 200), 0.7)] == [1.0, 0.8]  # a higher threshold keeps only the hotter areas  # the 2 x 2 block counts; the line does not


def test_overlay_and_outline_keep_the_size():
    im = texture(9)
    m = np.random.default_rng(0).random((37, 37)).astype(np.float32)
    m[0] = np.nan
    assert cm.overlay(im, m).size == im.size
    out = cm.outline(im, [(10, 10, 100, 100), (200, 200, 300, 300)])
    assert out.size == im.size and np.asarray(out)[10, 50].tolist() == [255, 0, 0] and not np.array_equal(np.asarray(out), np.asarray(im))
