"""Test 4: a classic-vision change map to guide Luna. Rules: plan.md, "Test 4 rules: a classic-vision change map to guide the VLM".

Run from the repo root:  PYTHONUTF8=1 uv run python scripts/test4.py [--go] [--arms A1 A2 A3] [--limit N] [--fresh]
  no flags   the FREE parts only: change maps for the 125 pairs, alignment stats, the vision-only baseline (AUROC), the ladder
             images, the figures, and a summary of whatever answers are already cached
  --go       PAID (Luna): arms A1, A2, A3 on all 125 pairs, then (only when all three are done) the severity ladder with A0 and the
             best arm. --arms and --limit make it smaller: `--go --arms A2 --limit 5` is the smoke test (5 calls). Stops at $2 of spend.
  --fresh    recompute the cached alignments and maps (do this after changing rewalk/change_map.py)
Answers: runs/test4_cache/<arm>/run_1.json (a re-run makes no calls); alignments: runs/test4_cache/maps/. Outputs: results/test4/, the
ladder images and answer key: data/test_set_dallas/ladder/. Reuses scripts/test3.py and scripts/test3b.py.
"""
import argparse
import csv
import json
import os
import secrets
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import cv2
import matplotlib
import numpy as np
from PIL import Image

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test3  # noqa: E402
import test3b  # noqa: E402
from make_capture_variations import save  # noqa: E402  (stamps the "AI-edited" EXIF and the date)
from rewalk import change_map as cm, llm  # noqa: E402

ROOT, DATA = test3.ROOT, test3.DATA
LADDER = DATA / "ladder"
CACHE = ROOT / "runs" / "test4_cache"
OUT = ROOT / "results" / "test4"
FIG = OUT / "figures"
CAP = 2.00  # $ of Luna spend (the cache included) at which the harness stops
ARMS = ("A1", "A2", "A3")
SIMPLER = {"A1": 0, "A3": 1, "A2": 2}  # a tie in "most right on the 100" goes to the simpler arm
ALPHAS = (0.15, 0.30, 0.50)
LADDER_PERCENTILE = 80
LINE_A2 = ("After the two photos come close-ups of the areas an image-comparison tool marked as most changed (Area 1 to Area {k}, Photo 1 then Photo 2). "
           "The tool also reacts to light and camera differences, so judge each area yourself, and look outside these areas too.")
LINE_A3 = ("Red numbered boxes on both photos mark the areas an image-comparison tool found most changed. "
           "The tool also reacts to light and camera differences, so judge each area yourself, and look outside the boxes too.")
LEVELS = ["minor", "moderate", "severe"]
ALL_CATS = ["same"] + test3.CATS
EXPECT = {"same": "same", "minor": "worse", "moderate": "worse", "severe": "worse", "repaired": "repaired"}
A0_CACHE = test3.CACHE / "luna_high_v2" / "run_1.json"
DRAWS = np.random.default_rng(0).integers(0, 25, (2000, 25))  # 2000 resamplings of the 25 photos, seed 0
INK, MUTED, SURFACE = "#0b0b0b", "#52514e", "#fcfcfb"
COLOR = {"A0": "#8a8985", "A1": "#2a78d6", "A2": "#eb6834", "A3": "#1baf7a"}  # A0 is the neutral reference; the others are the validated slots 1-3
MARK = {"A0": "s", "A1": "o", "A2": "^", "A3": "D"}


# --- the pairs, and the change map for each (free) ---

def prepare(p, fresh=False):
    """Align and map one pair (cached in runs/test4_cache/maps/): {new, warped, raw, valid_frac, inliers, used}."""
    stem = CACHE / "maps" / p["key"].replace("|", "_")
    jpg, npz = stem.with_suffix(".jpg"), stem.with_suffix(".npz")
    new = Image.open(p["new"]).convert("RGB")
    if not fresh and jpg.exists() and npz.exists():
        z = np.load(npz)
    else:
        warped, info = cm.align(Image.open(p["old"]).convert("RGB"), new)
        z = {"raw": cm.raw_map(warped, new, info["valid"]), "valid_frac": info["valid"].mean(), "inliers": info["inliers"], "used": info["used_homography"]}
        stem.parent.mkdir(parents=True, exist_ok=True)
        warped.save(jpg, "JPEG", quality=95)
        np.savez_compressed(npz, **z)
    return {"new": new, "warped": Image.open(jpg).convert("RGB"), "raw": np.asarray(z["raw"]), "valid_frac": float(z["valid_frac"]),
            "inliers": int(z["inliers"]), "used": bool(z["used"])}


def map_row(p, d):
    """The numbers for one pair: alignment, regions, and the detector scores (the top region's mean)."""
    regs = cm.regions(cm.scale(d["raw"]), d["new"].size)
    return {"key": p["key"], "id": p["id"], "category": p["category"], "inliers": d["inliers"], "used_homography": d["used"],
            "valid_frac": d["valid_frac"], "n_regions": len(regs), "boxes": [r["box"] for r in regs],
            "top_scaled": regs[0]["score"] if regs else 0.0, "top_raw": float(d["raw"][regs[0]["cells"]].mean()) if regs else 0.0,
            "mean_raw": float(np.nanmean(d["raw"])), "cells": [r["cells"] for r in regs]}


def edit_mask(same_path, level_path, key, fresh=False):
    """Where an edit differs from the "same" redraw: the change map between them above its 80th percentile (a bool 37 x 37 array)."""
    d = prepare({"key": key, "old": same_path, "new": level_path}, fresh)
    m = cm.scale(d["raw"])
    return m > np.nanpercentile(m, LADDER_PERCENTILE), d["inliers"], d["used"]


# --- the severity ladder images (free) ---

def make_ladder(rows, masks):
    """75 images: for each photo, the severe edit blended into the same edit at alpha 0.15, 0.30 and 0.50 through a feathered mask.
    Existing images are kept. Writes data/test_set_dallas/ladder/<a15|a30|a50>/<hex>.jpg and answer_key.csv."""
    key_path = LADDER / "answer_key.csv"
    made = {(r["report_photo"], r["alpha"]): r for r in test3.read_csv(key_path)} if key_path.exists() else {}
    src = {(r["report_photo"], r["category"]): r for r in rows}
    for pid in sorted({r["report_photo"] for r in rows}):
        same, severe = src[pid, "same"], src[pid, "severe"]
        a, b = Image.open(DATA / same["photo"]).convert("RGB"), Image.open(DATA / severe["photo"]).convert("RGB")
        a = a.resize(b.size, Image.LANCZOS) if a.size != b.size else a
        w, h = b.size
        mask = cv2.GaussianBlur(cv2.resize(masks[pid].astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR), (0, 0), 0.75 * max(w, h) / 37).clip(0, 1)[..., None]
        for alpha in ALPHAS:
            tag = f"{alpha:.2f}"
            if (pid, tag) in made and (LADDER / made[pid, tag]["photo"]).exists():
                continue
            blend = (np.asarray(a, np.float32) * (1 - alpha * mask) + np.asarray(b, np.float32) * alpha * mask).round().astype(np.uint8)
            rel = f"a{round(alpha * 100):02d}/{secrets.token_hex(4)}.jpg"
            (LADDER / rel).parent.mkdir(parents=True, exist_ok=True)
            save(Image.fromarray(blend), LADDER / rel, "Re-Walk Dallas set (ladder: blend of gpt-image-1.5 edits)")
            made[pid, tag] = {"photo": rel, "set": "dallas_ladder", "report_photo": pid, "source": same["source"], "alpha": tag, "expected_verdict": "worse",
                              "same_photo": same["photo"], "severe_photo": severe["photo"], "mask": f"change map same vs severe, above the {LADDER_PERCENTILE}th percentile, feathered",
                              "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    cols = ["photo", "set", "report_photo", "source", "alpha", "expected_verdict", "same_photo", "severe_photo", "mask", "made_at"]
    with open(key_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(sorted(made.values(), key=lambda r: (r["report_photo"], r["alpha"])))
    return len(made)


def ladder_pairs():
    """The 75 ladder pairs, in the shape of Test 3b's: the report photo against the blended image, expected "worse"."""
    ctx = {r["id"]: r for r in test3.read_csv(ROOT / "data" / "report_context_dallas.csv")}
    out = []
    for r in test3.read_csv(LADDER / "answer_key.csv"):
        c, cat = ctx[r["report_photo"]], f"a{round(float(r['alpha']) * 100):02d}"
        out.append({"key": f"{r['report_photo']}|{cat}", "id": r["report_photo"], "category": cat, "expected": "worse", "old": ROOT / r["source"], "new": LADDER / r["photo"],
                    "prompt": test3b.PROMPT.format(system=c["system"], deficiency=c["deficiency"], recommendation=c["recommendation"])})
    return sorted(out, key=lambda p: (p["id"], p["category"]))


# --- the arms (paid) ---

def add_line(prompt, line):
    """The added line goes after the report text, before the numbered steps."""
    head, tail = prompt.split("\n\nWork in this order:", 1)
    return f"{head}\n\n{line}\n\nWork in this order:{tail}"


def crop(im, box, side=512):
    c = im.crop(box)
    s = side / max(c.size)
    return c.resize((max(1, round(c.width * s)), max(1, round(c.height * s))), Image.LANCZOS)


def request(arm, p, d):
    """(images, labels, prompt) for arm A1, A2 or A3. With no region (a flat map) A2 and A3 send the A1 request."""
    old, new = d["warped"], d["new"]
    regs = cm.regions(cm.scale(d["raw"]), new.size)
    if arm == "A1" or not regs:
        return [old, new], list(test3.LABELS), p["prompt"]
    if arm == "A3":
        boxes = [r["box"] for r in regs]
        return [cm.outline(old, boxes), cm.outline(new, boxes)], list(test3.LABELS), add_line(p["prompt"], LINE_A3)
    images, labels = [old, new], list(test3.LABELS)
    for k, r in enumerate(regs, 1):
        for n, im in ((1, old), (2, new)):
            images.append(crop(im, r["box"]))
            labels.append(f"Area {k}, Photo {n}:")
    return images, labels, add_line(p["prompt"], LINE_A2.format(k=len(regs)))


def cached(arm):
    path = CACHE / arm / "run_1.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def cached_spend():
    return sum(test3.dollars(r["usage"]) for d in CACHE.glob("*/run_1.json") for r in json.loads(d.read_text(encoding="utf-8")).values())


def make_ask(arm, spent):
    """The request function for run_model: arm = A1/A2/A3, or ladder_A0 / ladder_A1 ... for the ladder. Counts spend and stops at CAP."""
    base = arm.removeprefix("ladder_")

    def ask(p):
        if spent[0] >= CAP:
            raise SystemExit(f"stopped: Luna spend ${spent[0]:.2f} reached the ${CAP:.2f} cap")
        if base == "A0":
            a = test3b.ask(p)  # Test 3b's own request: Photo 1 enlarged, not aligned
        else:
            images, labels, prompt = request(base, p, prepare(p))  # the free part has just (re)made the maps
            a = llm.ask_json(prompt, images, test3b.SCHEMA, labels=labels, system=test3b.SYSTEM)
            if isinstance(a, dict):
                a["reason"] = f"P1: {a.get('photo1_damage', '')} | P2: {a.get('photo2_damage', '')} | DIFF: {a.get('differences', '')}"
        spent[0] += test3.dollars((a.get("_usage") if isinstance(a, dict) else None) or {})
        return a
    return ask


def run_paid(arms, todo, spent):
    os.environ["REWALK_VLM_DETAIL"] = "high"
    old_setting = test3.setting
    test3.setting = lambda model: {"REWALK_VLM_REASONING": "high"}  # Luna, high reasoning, for every arm
    try:
        for arm in arms:
            test3.run_model(arm, 1, todo, ask=make_ask(arm, spent), cache=CACHE)
    finally:
        test3.setting = old_setting


# --- scoring ---

def vec(done, cat, ids, want=None):
    """1 where the answer for each photo is the expected one (or `want`), else 0."""
    return np.array([done[f"{i}|{cat}"]["verdict"] == (want or EXPECT.get(cat, "worse")) for i in ids], float)


def complete(done, pairs):
    return all(p["key"] in done for p in pairs)


def ci(v, draws=DRAWS):
    s = v[draws].sum(1)
    return np.percentile(s, 2.5), np.percentile(s, 97.5)


def rng_text(v, n=25):
    lo, hi = ci(v)
    return f"{v.sum():.0f}/{n} ({lo:.0f}-{hi:.0f})"


def auroc(pos, neg):
    d = pos[..., :, None] - neg[..., None, :]
    return (d > 0).mean((-1, -2)) + 0.5 * (d == 0).mean((-1, -2))


def best_arm(totals):
    """Most right on the 100; a tie goes to the simpler arm (A1 < A3 < A2)."""
    return min(totals, key=lambda a: (-totals[a], SIMPLER[a]))


def money(done):
    return sum(test3.dollars(r["usage"]) for r in done.values())


# --- figures ---

def style():
    plt.rcParams.update({"figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "text.color": INK, "axes.labelcolor": MUTED,
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#c9c8c2", "axes.spines.top": False, "axes.spines.right": False,
                         "font.size": 10, "axes.grid": True, "grid.color": "#e6e5e0", "grid.linewidth": 0.6, "axes.axisbelow": True})


def fig_strips(pairs_by_key, ids):
    """One strip per category: 3 photos (a fixed random pick, seed 0) x [Photo 1 warped, Photo 2, heat map, boxes]."""
    pick = [ids[i] for i in np.random.default_rng(0).permutation(len(ids))[:3]]
    for cat in ALL_CATS:
        ds = [(pid, prepare(pairs_by_key[f"{pid}|{cat}"])) for pid in pick]
        ratios = [d["new"].height / d["new"].width for _, d in ds]
        height = 3 * sum(ratios) + 0.9
        fig = plt.figure(figsize=(12, height))
        gs = fig.add_gridspec(3, 4, height_ratios=ratios, hspace=0.04, wspace=0.03, left=0.01, right=0.99, top=1 - 0.75 / height, bottom=0.01)
        for r, (pid, d) in enumerate(ds):
            m = cm.scale(d["raw"])
            boxes = [x["box"] for x in cm.regions(m, d["new"].size)]
            for c, (title, im) in enumerate([("Photo 1 (report photo, warped)", d["warped"]), ("Photo 2 (new)", d["new"]), ("change map on Photo 2", cm.overlay(d["new"], m)),
                                             ("top 3 areas on Photo 2", cm.outline(d["new"], boxes))]):
                ax = fig.add_subplot(gs[r, c])
                ax.imshow(im)
                ax.set_axis_off()
                if r == 0:
                    ax.set_title(title, fontsize=10, color=MUTED)
                if c == 0:
                    ax.text(0.02, 0.03, f"{pid}: {d['inliers']} inliers" + ("" if d["used"] else ", fallback"), transform=ax.transAxes, color="white", fontsize=9,
                            bbox={"facecolor": "black", "alpha": 0.55, "pad": 2, "edgecolor": "none"})
        fig.suptitle(f"{cat}: the report photo vs its AI-edited photo", x=0.01, ha="left", fontsize=12, y=1 - 0.08 / height)
        fig.savefig(FIG / f"strip_{cat}.png", dpi=80)
        plt.close(fig)
    return pick


def fig_auroc(table):
    """table: {level: {stat: (auroc, lo, hi)}} -> one bar chart with 95% ranges."""
    fig, ax = plt.subplots(figsize=(7, 4.8))
    levels, stats = list(table), [("top_scaled", "top-area score, scaled 0-1 per pair (the rule)", "#2a78d6"), ("top_raw", "top-area score, raw 1 - cosine", "#eb6834")]
    for j, (stat, label, col) in enumerate(stats):
        x = np.arange(len(levels)) + (j - 0.5) * 0.36
        v = np.array([table[l][stat] for l in levels])
        ax.bar(x, v[:, 0], 0.34, color=col, label=label)
        ax.errorbar(x, v[:, 0], yerr=[v[:, 0] - v[:, 1], v[:, 2] - v[:, 0]], fmt="none", ecolor=INK, elinewidth=1, capsize=3)
        for xi, vi in zip(x, v[:, 0]):
            ax.text(xi, 1.02, f"{vi:.2f}", ha="center", fontsize=9, color=INK)
    ax.axhline(0.5, color=MUTED, lw=1, ls="--")
    ax.text(len(levels) - 0.55, 0.51, "chance", color=MUTED, fontsize=9, ha="right")
    ax.set_xticks(range(len(levels)), levels)
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("AUROC against the 25 \"same\" photos")
    ax.set_title("Can the change map alone tell an edit from a redraw?", loc="left", fontsize=11, color=INK)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "auroc.png", dpi=110)
    plt.close(fig)


def fig_detection(series, ladder):
    """series: {arm: {cat: v}} on same/minor/moderate/severe; ladder: {arm: {x label: v}} -> share answered worse, with 95% ranges."""
    fig, axes = plt.subplots(1, 2 if ladder else 1, figsize=(11 if ladder else 6, 4), squeeze=False)
    for ax, data, title in [(axes[0, 0], series, "AI edits: same, minor, moderate, severe")] + ([(axes[0, 1], ladder, "Ladder: severe blended into same")] if ladder else []):
        for arm, d in data.items():
            xs = list(d)
            rate = np.array([d[x].mean() for x in xs])
            lohi = np.array([np.percentile(d[x][DRAWS].mean(1), [2.5, 97.5]) for x in xs])
            ax.errorbar(range(len(xs)), rate, yerr=[rate - lohi[:, 0], lohi[:, 1] - rate], color=COLOR[arm], marker=MARK[arm], ms=6, lw=1.5, capsize=3, label=arm)
        ax.set_xticks(range(len(xs)), xs)
        ax.set_ylim(-0.03, 1.05)
        ax.set_ylabel("share answered \"worse\"")
        ax.set_title(title, loc="left", fontsize=10, color=INK)
        ax.legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIG / "detection.png", dpi=110)
    plt.close(fig)


# --- the summary ---

def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]


def usage(done):
    n = len(done)
    return n, {k: sum(r["usage"].get(k, 0) for r in done.values()) for k in ("tokens_in", "tokens_out", "seconds")}


def estimate(done, n_scored=125, n_ladder=75):
    """What the full paid run still costs, as table rows: A1 and A3 at A0's tokens per call (same two photos), A2 at its own measured tokens
    (A0's if it has none yet), the ladder's A0 at A0's, and the ladder's best arm at the dearest of A1-A3 (the best arm is not known yet)."""
    per = lambda d: (sum(r["usage"]["tokens_in"] for r in d.values()) / len(d), sum(r["usage"]["tokens_out"] for r in d.values()) / len(d)) if d else None
    a0, a2 = per(done["A0"]), per(done["A2"]) or per(done["A0"])
    items = [("A1", n_scored - len(done["A1"]), a0), ("A2", n_scored - len(done["A2"]), a2), ("A3", n_scored - len(done["A3"]), a0),
             ("ladder, A0", n_ladder - len(cached("ladder_A0")), a0), ("ladder, best arm (worst case: A2's tokens)", n_ladder - len(cached("ladder_A2")), a2)]
    rows = [[n, c, f"{c * t[0]:,.0f}", f"{c * t[1]:,.0f}", f"${test3.dollars({'tokens_in': c * t[0], 'tokens_out': c * t[1]}):.3f}"] for n, c, t in items]
    tot = [sum(x[1] for x in rows), sum(c * t[0] for _, c, t in items), sum(c * t[1] for _, c, t in items)]
    return rows + [["**all**", tot[0], f"{tot[1]:,.0f}", f"{tot[2]:,.0f}", f"**${test3.dollars({'tokens_in': tot[1], 'tokens_out': tot[2]}):.3f}**"]]


def write_summary(rows, auroc_rows, hits, align_stats, extra):
    s = ["# Test 4: a classic-vision change map to guide Luna", "",
         "Rules: plan.md, \"Test 4 rules\". 100 scored Dallas pairs (minor, moderate, severe, repaired) plus the 25 \"same\" pairs as a check only. 95% ranges are from "
         "resampling the 25 photos (2000 draws, seed 0). The free parts (maps, AUROC, ladder images) make no API call.", ""]
    s += ["## Alignment (LightGlue + DISK, RANSAC homography; fewer than 15 inliers or a degenerate warp falls back to the enlarged photo)", ""]
    s += table(["category", "pairs", "homography used", "fallback", "inliers: median (min-max)", "warped area covers (min)"], align_stats)
    s += ["", f"All 125 pairs: {sum(r['used_homography'] for r in rows)} used the homography, {sum(not r['used_homography'] for r in rows)} fell back.", ""]
    s += ["## Vision-only baseline: the change map as a detector (no model)", "",
          "Score = the mean of the top-ranked area. \"Scaled\" is the rule's 0-1 scaling per pair (so it measures how peaked the map is, not how big the change is); "
          "\"raw\" is the unscaled mean of 1 - cosine over the same area, which can be compared between pairs. AUROC of each category against the 25 \"same\" pairs "
          "(0.5 = chance).", ""]
    s += table(["against same", "AUROC scaled (95%)", "AUROC raw (95%)"], auroc_rows) + [""]
    cat_rows = []
    for c in ALL_CATS:
        r = [x for x in rows if x["category"] == c]
        cat_rows.append([c, f"{np.mean([x['top_scaled'] for x in r]):.3f}", f"{np.mean([x['top_raw'] for x in r]):.3f}", f"{np.mean([x['mean_raw'] for x in r]):.3f}",
                         f"{np.mean([x['n_regions'] for x in r]):.1f}"])
    s += ["Mean score by category:", ""] + table(["category", "top area, scaled", "top area, raw", "whole map, raw", "areas found"], cat_rows) + [""]
    s += ["Where the top areas fall (a rough check of whether the map points at the edit). The edit mask is the change map between the \"same\" photo and the edit, above its "
          "80th percentile (20% of patches by construction, so a random patch is inside it 20% of the time). The score is the share of the top area's patches inside the "
          "mask, averaged over the 25 photos; the control uses the same mask on the report photo vs the \"same\" photo's areas.", ""]
    s += table(["edit", "top area 1 in mask", "top 3 areas in mask", "control: area 1 for same", "control: top 3 for same"], hits) + [""]
    s += ["## What the example strips show (looked at by eye, 2026-12-01; figures/strip_<category>.png, 3 photos each: p046_1, p020_1, p041_1)", "",
          "- **severe and moderate:** the hottest areas sit on the edited damage in most rows (the spalled, rusted column; the broken crack; the drips under the beam), "
          "but the maps also glow on untouched parts (the car, the ceiling, the ground), and where the AI redrew a wide area the top area is a very large box.",
          "- **minor:** the hot spots are scattered over the photo and only partly on the new damage; the map mostly shows the redraw's own texture and light changes.",
          "- **repaired:** the heat covers the cleaned area, but broadly, and the top areas are large boxes that also take in unchanged concrete.",
          "- **same:** a redraw with no edit still gets bright patches and three boxes, because each map is scaled to 0-1 per pair; the pictures alone cannot say \"no change\", "
          "only the raw scores can (see the AUROC table).",
          "- **alignment:** with fewer than 15 matches (most severe and repaired pairs) the map compares the enlarged photo with the redraw unaligned, and the redraw is often shifted or "
          "zoomed by tens of pixels even for \"same\", so part of the heat there is misalignment, not damage.",
          "- **ladder images** (checked on two photos): the severe edit fades in as expected; where the severe edit also changed the shape of the item (the column), the blend shows faint double edges.", ""]
    s += extra
    (OUT / "summary.md").write_text("\n".join(s) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--go", action="store_true", help="PAID: ask Luna (without it, only the free parts run)")
    ap.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS))
    ap.add_argument("--limit", type=int, help="only the first N pairs (N=5: the first photo's same, minor, moderate, severe and repaired)")
    ap.add_argument("--fresh", action="store_true", help="recompute the cached alignments and maps")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    style()
    todo = test3b.all_pairs()
    assert len(todo) == 125, len(todo)
    scored = [p for p in todo if p["category"] != "same"]
    ids = sorted({p["id"] for p in todo})
    by_key = {p["key"]: p for p in todo}
    keyrows = test3.read_csv(DATA / "answer_key.csv")

    # free: the 125 maps
    rows = []
    for n, p in enumerate(todo, 1):
        rows.append(map_row(p, prepare(p, args.fresh)))
        if n % 25 == 0:
            print(f"maps {n}/125", flush=True)
    rk = {r["key"]: r for r in rows}

    # free: alignment stats, AUROC, localisation
    align_stats = []
    for c in ALL_CATS + ["all"]:
        r = [x for x in rows if c in (x["category"], "all")]
        inl = [x["inliers"] for x in r]
        align_stats.append([c, len(r), sum(x["used_homography"] for x in r), sum(not x["used_homography"] for x in r),
                            f"{np.median(inl):.0f} ({min(inl)}-{max(inl)})", f"{min(x['valid_frac'] for x in r):.2f}"])
    auroc_rows, au_csv, au_fig = [], [], {}
    for lvl in LEVELS + ["repaired"]:
        au_fig[lvl] = {}
        for stat in ("top_scaled", "top_raw"):
            pos, neg = (np.array([rk[f"{i}|{c}"][stat] for i in ids]) for c in (lvl, "same"))
            a, boot = auroc(pos, neg), auroc(pos[DRAWS], neg[DRAWS])
            au_fig[lvl][stat] = (float(a), *np.percentile(boot, [2.5, 97.5]))
            au_csv.append([lvl, stat, f"{a:.4f}", f"{au_fig[lvl][stat][1]:.4f}", f"{au_fig[lvl][stat][2]:.4f}"])
        auroc_rows.append([lvl] + [f"{au_fig[lvl][s][0]:.2f} ({au_fig[lvl][s][1]:.2f}-{au_fig[lvl][s][2]:.2f})" for s in ("top_scaled", "top_raw")])
    masks, hits = {}, []
    for lvl in LEVELS:
        p1, p3, c1, c3 = [], [], [], []
        for i in ids:
            same_row = next(r for r in keyrows if r["report_photo"] == i and r["category"] == "same")
            lvl_row = next(r for r in keyrows if r["report_photo"] == i and r["category"] == lvl)
            mask, _, _ = edit_mask(DATA / same_row["photo"], DATA / lvl_row["photo"], f"{i}|edit_{lvl}", args.fresh)
            masks[i, lvl] = mask
            for out1, out3, r in ((p1, p3, rk[f"{i}|{lvl}"]), (c1, c3, rk[f"{i}|same"])):
                out1.append(mask[r["cells"][0]].mean() if r["cells"] else 0.0)
                out3.append(mask[np.any(r["cells"], 0)].mean() if r["cells"] else 0.0)
        hits.append([lvl] + [f"{np.mean(v):.2f}" for v in (p1, p3, c1, c3)])
    print("edit masks done", flush=True)

    # free: the ladder images
    n_ladder = make_ladder(keyrows, {i: masks[i, "severe"] for i in ids})
    print(f"ladder images: {n_ladder}", flush=True)

    # paid (only with --go)
    spent = [cached_spend()]
    if args.go:
        subset = todo[:args.limit] if args.limit else todo
        print(f"Luna spend so far (cache) ${spent[0]:.3f}; cap ${CAP:.2f}", flush=True)
        run_paid(args.arms, subset, spent)
        if not args.limit and set(args.arms) == set(ARMS):
            totals = {a: sum(vec(cached(a), c, ids).sum() for c in test3.CATS) for a in ARMS}
            best = best_arm(totals)
            print("right on the 100:", totals, "-> best", best, flush=True)
            run_paid(["ladder_A0", f"ladder_{best}"], ladder_pairs(), spent)
        print(f"Luna spend now ${spent[0]:.3f}", flush=True)

    # the answers that exist, scored
    extra, done, series = [], {"A0": json.loads(A0_CACHE.read_text(encoding="utf-8"))}, {}
    for a in ARMS:
        done[a] = cached(a)
    extra += ["## The arms (Luna, high reasoning, high detail, one run each)", "",
              "A0 is Test 3b as cached (Photo 1 enlarged, not aligned). A1 aligned; A2 aligned + close-ups; A3 aligned + red numbered outlines.", ""]
    full = [a for a in ["A0"] + list(ARMS) if complete(done[a], todo)]
    if full:
        head = ["arm"] + test3.CATS + ["all 100", "vs A0 (paired, 95%)", "\"same\" photos: worse / repaired / same / cant_tell"]
        trs = []
        for a in full:
            v = {c: vec(done[a], c, ids) for c in test3.CATS}
            tot = sum(v.values())
            d0 = tot - sum(vec(done["A0"], c, ids) for c in test3.CATS)
            lo, hi = np.percentile(d0[DRAWS].sum(1), [2.5, 97.5])
            cnt = Counter(str(done[a][f"{i}|same"]["verdict"]) for i in ids)
            trs.append([a] + [rng_text(v[c]) for c in test3.CATS] + [f"**{tot.sum():.0f}/100** ({np.percentile(tot[DRAWS].sum(1), 2.5):.0f}-{np.percentile(tot[DRAWS].sum(1), 97.5):.0f})",
                                                                      "-" if a == "A0" else f"{d0.sum():+.0f} ({lo:+.0f} to {hi:+.0f})",
                                                                      " / ".join(str(cnt[x]) for x in ("worse", "repaired", "same", "cant_tell"))])
        extra += table(head, trs) + [""]
    for a in ["A0"] + list(ARMS):
        if done[a]:
            n, t = usage(done[a])
            valid = sum(r["verdict"] is not None for r in done[a].values())
            extra.append(f"- **{a}:** {n} answers ({valid} valid), {t['tokens_in'] / n:.0f} tokens in and {t['tokens_out'] / n:.0f} out per answer, "
                         f"{t['seconds'] / n:.1f} s per answer, ${money(done[a]) / n:.4f} per answer, ${money(done[a]):.3f} in all" + ("" if complete(done[a], todo) else " (not complete: a partial run)") + ".")
    if not all(complete(done[a], todo) for a in ARMS):
        extra += ["", "Still to pay for the full run (calls left; tokens from the answers so far, see the function `estimate`):", ""] + table(["part", "calls", "tokens in", "tokens out", "dollars"], estimate(done))
    extra += ["", f"Alignment fallbacks (all arms use the same maps): {sum(not r['used_homography'] for r in rows)} of 125 pairs. Cached Luna spend for Test 4: ${spent[0]:.3f} (cap ${CAP:.2f}).", ""]
    if len(full) == 4:
        best = best_arm({a: sum(vec(done[a], c, ids).sum() for c in test3.CATS) for a in ARMS})
        extra += [f"Best arm by the rule (most right on the 100, a tie to the simpler): **{best}**.", ""]
        series = {a: {c: vec(done[a], c, ids, "worse") for c in ["same"] + LEVELS} for a in ["A0"] + list(ARMS)}
        ladder_series = {}
        lp = ladder_pairs()
        for arm in ("ladder_A0", f"ladder_{best}"):
            d = cached(arm)
            if complete(d, lp):
                nm = arm.removeprefix("ladder_")
                ladder_series[nm] = {"same": series[nm]["same"], **{f"{a:.2f}": vec(d, f"a{round(a * 100):02d}", ids, "worse") for a in ALPHAS}, "severe": series[nm]["severe"]}
        if ladder_series:
            extra += ["## Severity ladder: share answered \"worse\" (expected: worse; \"same\" is the false-alarm rate)", ""]
            trs = [[nm] + [f"{v[x].mean():.2f} ({np.percentile(v[x][DRAWS].mean(1), 2.5):.2f}-{np.percentile(v[x][DRAWS].mean(1), 97.5):.2f})" for x in v] for nm, v in ladder_series.items()]
            extra += table(["arm"] + [f"alpha {x}" if x[0].isdigit() else x for x in next(iter(ladder_series.values()))], trs) + [""]
            extra += ["Minor and moderate (the AI's own small edits) for each arm: " + "; ".join(f"{a} {series[a]['minor'].mean():.2f} and {series[a]['moderate'].mean():.2f}" for a in series) + ".", ""]
        fig_detection({a: series[a] for a in series}, ladder_series)
    with open(OUT / "per_pair.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", "category", "expected"] + [f"{a}_{x}" for a in ["A0"] + list(ARMS) for x in ("verdict",)])
        for p in todo:
            w.writerow([p["key"], p["category"], p["expected"]] + [done[a].get(p["key"], {}).get("verdict", "") for a in ["A0"] + list(ARMS)])
    with open(OUT / "maps.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", "category", "inliers", "used_homography", "valid_frac", "n_regions", "top_scaled", "top_raw", "mean_raw", "boxes"])
        for r in rows:
            w.writerow([r["key"], r["category"], r["inliers"], r["used_homography"], f"{r['valid_frac']:.3f}", r["n_regions"], f"{r['top_scaled']:.4f}", f"{r['top_raw']:.4f}",
                        f"{r['mean_raw']:.4f}", json.dumps(r["boxes"])])
    with open(OUT / "auroc.csv", "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["level", "score", "auroc", "lo95", "hi95"]] + au_csv)
    write_summary(rows, auroc_rows, hits, align_stats, extra)
    fig_auroc(au_fig)
    fig_strips(by_key, ids)
    print("wrote", OUT / "summary.md")


if __name__ == "__main__":
    main()
