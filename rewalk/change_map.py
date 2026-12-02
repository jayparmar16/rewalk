"""A classic-vision change map between two photos of the same spot (Test 4; rules in plan.md). No API calls.

align       LightGlue (DISK) matches + a RANSAC homography warp the old photo onto the new one.
raw_map     DINOv2-base patch features of both photos at 518 px (37 x 37 patches); 1 - cosine per patch; patches outside
            the warped area ignored (NaN); 3 x 3 smoothing.
change_map  raw_map scaled to 0..1 per pair.
regions     the top connected areas above the 90th percentile, as padded boxes in new-image pixels.
overlay / outline   the heat map or the boxes drawn on an image.
Models load once per process, on the GPU if there is one.
"""
from functools import cache

import cv2
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont

from rewalk.match import DEVICE

SIZE = 518              # DINOv2 input side; patch 14 -> 37 x 37 patches
MIN_INLIERS = 15        # fewer RANSAC inliers: fall back to the plain enlarged old photo
RANSAC_PX = 4.0         # homography inlier distance, in pixels of the new photo
MIN_COVER = 0.6         # the warped old photo must cover at least this share of the new photo's frame, else the homography is "degenerate" (a few matches can fit a wild warp)
VALID_FRAC = 0.9        # a patch counts only if at least this much of it lies inside the warped area
FLAT = 1e-3             # a raw map whose range is below this is flat (identical photos): it scales to all zeros, not to noise
PERCENTILE, PAD, MIN_BLOCK = 90, 0.15, 2
MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)


# --- models, loaded once ---

@cache
def _lightglue():
    from lightglue import DISK, LightGlue
    return DISK(max_num_keypoints=2048).eval().to(DEVICE), LightGlue(features="disk").eval().to(DEVICE)


@cache
def _dino():
    from transformers import AutoModel
    return AutoModel.from_pretrained("facebook/dinov2-base").to(DEVICE).eval()


def _match(a, b):
    """LightGlue (DISK) matched points of two PIL images: two (N, 2) arrays in pixels of a and of b (as match.lightglue_inliers, but it keeps the points)."""
    from lightglue.utils import numpy_image_to_torch, rbd
    extractor, matcher = _lightglue()
    small, scale = [], []
    for im in (a, b):
        s = im.copy()
        s.thumbnail((1024, 1024))
        small.append(s)
        scale.append(im.width / s.width)
    with torch.no_grad():
        fa, fb = (extractor.extract(numpy_image_to_torch(np.asarray(s)).to(DEVICE)) for s in small)
        m = rbd(matcher({"image0": fa, "image1": fb}))["matches"]
        p0 = rbd(fa)["keypoints"][m[:, 0]].cpu().numpy() * scale[0]
        p1 = rbd(fb)["keypoints"][m[:, 1]].cpu().numpy() * scale[1]
    return p0, p1


def _features(im):
    """DINOv2 patch tokens of a PIL image squeezed to 518 x 518: a (37, 37, D) array of unit vectors."""
    x = np.asarray(im.convert("RGB").resize((SIZE, SIZE), Image.BICUBIC), np.float32) / 255
    x = torch.from_numpy((x - MEAN) / STD).permute(2, 0, 1)[None].to(DEVICE)
    with torch.no_grad():
        t = _dino()(pixel_values=x).last_hidden_state[0, 1:]  # last_hidden_state, not pooler_output; [0] is the CLS token
    n = SIZE // 14
    return torch.nn.functional.normalize(t.float(), dim=-1).reshape(n, n, -1).cpu().numpy()


# --- align ---

def _homography(p0, p1, size):
    """(H, inliers); H is None for too few inliers or a degenerate warp (non-finite, flipped, folded; the coverage check is in align)."""
    if len(p0) < 4:
        return None, 0
    try:
        H, mask = cv2.findHomography(p0, p1, cv2.USAC_MAGSAC, RANSAC_PX, maxIters=10000, confidence=0.999)
    except cv2.error:
        return None, 0
    if H is None or mask is None:
        return None, 0
    n = int(mask.sum())
    w, h = size
    corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    q = cv2.perspectiveTransform(corners[None], H)[0] if np.isfinite(H).all() else None
    ok = q is not None and np.isfinite(q).all() and cv2.isContourConvex(q) and cv2.contourArea(q, True) / cv2.contourArea(corners, True) > 0  # not folded, not mirrored
    return (H if ok and n >= MIN_INLIERS else None), n


def align(old, new):
    """Warp `old` onto `new`: (warped_old as a PIL image of new's size, {inliers, used_homography, valid}); valid is a bool array, False outside the warp.
    Fewer than MIN_INLIERS inliers or a degenerate homography (including a warp that covers less than MIN_COVER of the new frame): the plain
    enlarged old photo, used_homography False."""
    old = old.convert("RGB").resize(new.size, Image.LANCZOS)  # Photo 1 enlarged to Photo 2's size, as in Test 3b
    H, n = _homography(*_match(old, new), new.size)
    if H is not None:
        valid = cv2.warpPerspective(np.ones(new.size[::-1], np.uint8), H, new.size, flags=cv2.INTER_NEAREST).astype(bool)
        if valid.mean() >= MIN_COVER:
            return Image.fromarray(cv2.warpPerspective(np.asarray(old), H, new.size, flags=cv2.INTER_LINEAR)), {"inliers": n, "used_homography": True, "valid": valid}
    return old, {"inliers": n, "used_homography": False, "valid": np.ones(new.size[::-1], bool)}


# --- change map ---

def raw_map(warped_old, new, valid=None):
    """1 - cosine similarity of the DINOv2 patch features, smoothed 3 x 3 over the patches that count; NaN for patches outside the warped area. (37, 37) floats."""
    d = np.clip(1 - (_features(warped_old) * _features(new)).sum(-1), 0, None).astype(np.float32)
    n = d.shape[0]
    ok = np.ones(d.shape, bool) if valid is None else cv2.resize(valid.astype(np.float32), (n, n), interpolation=cv2.INTER_AREA) >= VALID_FRAC
    blur = lambda a: cv2.blur(a, (3, 3), borderType=cv2.BORDER_CONSTANT)  # blurring the values and the mask alike gives the mean of the neighbours that count
    return np.where(ok, blur(np.where(ok, d, 0)) / np.maximum(blur(ok.astype(np.float32)), 1e-6), np.nan)


def scale(raw):
    """Scale to 0..1 over the patches that count. A flat map (range below FLAT) becomes all zeros, so identical photos get no hot spot."""
    if np.isnan(raw).all():
        return raw
    lo, hi = np.nanmin(raw), np.nanmax(raw)
    return np.where(np.isnan(raw), np.nan, (raw - lo) / (hi - lo) if hi - lo >= FLAT else 0.0)


def change_map(warped_old, new, valid_mask=None):
    """(37, 37) floats scaled to 0..1 per pair; NaN where the warped old photo does not cover the new one."""
    return scale(raw_map(warped_old, new, valid_mask))


def regions(m, size, k=3):
    """The top k connected areas of patches above the 90th percentile that contain a 2 x 2 block of patches, ranked by mean score.
    size = (width, height) of the new photo. Each is {box: (x0, y0, x1, y1) in its pixels, padded 15% and kept inside it, score: mean of m, cells: bool patch mask}.
    Fewer than k when fewer areas qualify; none for an all-NaN or flat map."""
    if np.isnan(m).all():
        return []
    hot = (np.nan_to_num(m, nan=-1) > np.nanpercentile(m, PERCENTILE)).astype(np.uint8)
    _, lab = cv2.connectedComponents(hot, connectivity=8)
    blocks = hot[1:, 1:] & hot[:-1, 1:] & hot[1:, :-1] & hot[:-1, :-1]  # blocks[i, j]: patches (i..i+1, j..j+1) are all hot
    found = [lab == c for c in sorted(set(lab[:-1, :-1][blocks.astype(bool)]))]
    found.sort(key=lambda cells: -np.nanmean(m[cells]))
    (w, h), (rows, cols), out = size, m.shape, []
    for cells in found[:k]:
        ys, xs = np.where(cells)
        x0, x1, y0, y1 = xs.min() * w / cols, (xs.max() + 1) * w / cols, ys.min() * h / rows, (ys.max() + 1) * h / rows
        px, py = PAD * (x1 - x0), PAD * (y1 - y0)
        box = (max(0, round(x0 - px)), max(0, round(y0 - py)), min(w, round(x1 + px)), min(h, round(y1 + py)))
        out.append({"box": box, "score": float(np.nanmean(m[cells])), "cells": cells})
    return out


# --- pictures ---

def overlay(image, m, alpha=0.8):
    """`image` with the map as an inferno heat map over it; the stronger the change, the stronger the colour (NaN: none)."""
    w, h = image.size
    heat = np.nan_to_num(cv2.resize(m.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR), nan=0.0).clip(0, 1)
    color = cv2.cvtColor(cv2.applyColorMap((heat * 255).astype(np.uint8), cv2.COLORMAP_INFERNO), cv2.COLOR_BGR2RGB)
    a = (alpha * heat)[..., None]
    return Image.fromarray((np.asarray(image.convert("RGB")) * (1 - a) + color * a).astype(np.uint8))


def outline(image, boxes, color=(255, 0, 0)):
    """A copy of `image` with each box (x0, y0, x1, y1) drawn as a thin outline, numbered 1, 2, ... in a small tag at its top left."""
    im = image.convert("RGB")
    draw, line = ImageDraw.Draw(im), max(2, round(max(im.size) / 400))
    font = ImageFont.load_default(size=max(14, round(max(im.size) / 40)))
    for i, (x0, y0, x1, y1) in enumerate(boxes, 1):
        draw.rectangle((x0, y0, x1, y1), outline=color, width=line)
        tag = draw.textbbox((x0 + line, y0 + line), str(i), font=font)
        draw.rectangle((tag[0] - 2, tag[1] - 2, tag[2] + 2, tag[3] + 2), fill=color)
        draw.text((x0 + line, y0 + line), str(i), fill=(255, 255, 255), font=font)
    return im
