"""Test 4: a classic-vision change map to guide Luna. Rules: plan.md, "Test 4 rules: a classic-vision change map to guide the VLM", with its "Amendment (2026-12-01 ...)".

Run from the repo root:  PYTHONUTF8=1 uv run python scripts/test4.py [--go] [--arms A1 A2 A4] [--limit N] [--fresh]
  no flags   the FREE parts only: change maps for the 125 pairs, alignment stats, the vision-only baseline (AUROC), the ladder
             images, the figures, and a summary of whatever answers are already cached
  --go       PAID (Luna): arms A1, A2, A4 on all 125 pairs, then (only when all three are done) the severity ladder with A0 and the
             best arm. --arms and --limit make it smaller: `--go --arms A2 --limit 5` is a 5-call smoke test. Stops at $2 of spend.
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
import openai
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
ARMS = ("A1", "A2", "A4")
SIMPLER = {"A1": 0, "A2": 1, "A4": 2}  # a tie in "most right on the 100" goes to the simpler arm
ALPHAS = (0.15, 0.30, 0.50)
LADDER_PERCENTILE = 80
LINE_A2 = ("After the two photos come close-ups of the areas an image-comparison tool marked as most changed (Area 1 to Area {k}, Photo 1 then Photo 2). "
           "The tool also reacts to light and camera differences, so judge each area yourself, and look outside these areas too.")
LINE_A4 = ("After the two photos come close-ups of the four quarters of both photos (top left, top right, bottom left, bottom right; Photo 1 then Photo 2), "
           "so you can look at small details. Check every quarter.")
QUARTERS = ["top left", "top right", "bottom left", "bottom right"]
RAW_MAX = 0.8  # the heat maps in the figures show the raw score on one fixed scale, 0 to RAW_MAX
LEVELS = ["minor", "moderate", "severe"]
ALL_CATS = ["same"] + test3.CATS
EXPECT = {"same": "same", "minor": "worse", "moderate": "worse", "severe": "worse", "repaired": "repaired"}
A0_CACHE = test3.CACHE / "luna_high_v2" / "run_1.json"
DRAWS = np.random.default_rng(0).integers(0, 25, (2000, 25))  # 2000 resamplings of the 25 photos, seed 0
INK, MUTED, SURFACE = "#0b0b0b", "#52514e", "#fcfcfb"
COLOR = {"A0": "#8a8985", "A1": "#2a78d6", "A2": "#eb6834", "A4": "#1baf7a"}  # A0 is the neutral reference; the others are the validated slots 1-3
MARK = {"A0": "s", "A1": "o", "A2": "^", "A4": "D"}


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
    """The numbers for one pair: alignment and the detector scores. top_scaled / top_raw: the mean of the top area of the first rule (the scaled map above its 90th
    percentile), on the scaled and on the raw map; max_raw: the highest raw patch (the number T is made from). The regions of the amended rule come later, in add_regions."""
    scaled = cm.scale(d["raw"])
    regs = cm.regions(scaled, d["new"].size, np.nanpercentile(scaled, 90))
    return {"key": p["key"], "id": p["id"], "category": p["category"], "inliers": d["inliers"], "used_homography": d["used"], "valid_frac": d["valid_frac"],
            "size": d["new"].size, "raw": d["raw"], "top_scaled": regs[0]["score"] if regs else 0.0, "top_raw": float(d["raw"][regs[0]["cells"]].mean()) if regs else 0.0,
            "max_raw": float(np.nanmax(d["raw"])), "mean_raw": float(np.nanmean(d["raw"]))}


def threshold(rows):
    """T: the 95th percentile, over the 25 "same" pairs, of each pair's highest raw patch score (amended rules; set on the check-only "same" pairs)."""
    return float(np.percentile([r["max_raw"] for r in rows if r["category"] == "same"], 95))


def add_regions(rows, t):
    """The amended regions of every pair: connected areas with raw > T, at least 2 x 2 patches, top 3 by mean raw score."""
    for r in rows:
        regs = cm.regions(r["raw"], r["size"], t)
        r.update(n_regions=len(regs), boxes=[x["box"] for x in regs], cells=[x["cells"] for x in regs])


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


def request(arm, p, d, t):
    """(images, labels, prompt) for arm A1, A2 or A4; t is the threshold T. A2 with no region above T sends the A1 request (no close-ups, no added line)."""
    old, new = d["warped"], d["new"]
    images, labels = [old, new], list(test3.LABELS)
    if arm == "A4":  # no change map: both aligned photos cut into 2 x 2 equal quarters, 768 px on the long side
        w, h = new.size
        for k, (x, y) in enumerate([(0, 0), (1, 0), (0, 1), (1, 1)]):
            box = (x * w // 2, y * h // 2, w - (1 - x) * (w - w // 2), h - (1 - y) * (h - h // 2))
            for n, im in ((1, old), (2, new)):
                images.append(crop(im, box, 768))
                labels.append(f"Quarter {k + 1} ({QUARTERS[k]}), Photo {n}:")
        return images, labels, add_line(p["prompt"], LINE_A4)
    regs = cm.regions(d["raw"], new.size, t) if arm == "A2" else []
    for k, r in enumerate(regs, 1):
        for n, im in ((1, old), (2, new)):
            images.append(crop(im, r["box"]))
            labels.append(f"Area {k}, Photo {n}:")
    return images, labels, add_line(p["prompt"], LINE_A2.format(k=len(regs))) if regs else p["prompt"]


def cached(arm):
    path = CACHE / arm / "run_1.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def cached_spend():
    total = 0.0
    for d in CACHE.glob("*/run_1.json"):
        try:
            total += sum(test3.dollars(r["usage"]) for r in json.loads(d.read_text(encoding="utf-8")).values())
        except ValueError:  # another run is writing this file right now
            pass
    return total


def make_ask(arm, spent, t):
    """The request function for run_model: arm = A1/A2/A4, or ladder_A0 / ladder_A1 ... for the ladder. Counts spend and stops at CAP."""
    base = arm.removeprefix("ladder_")

    def ask(p):
        if spent[0] >= CAP:
            raise SystemExit(f"stopped: Luna spend ${spent[0]:.2f} reached the ${CAP:.2f} cap")
        if base == "A0":
            a = test3b.ask(p)  # Test 3b's own request: Photo 1 enlarged, not aligned
        else:
            images, labels, prompt = request(base, p, prepare(p), t)  # the free part has just (re)made the maps
            try:
                a = llm.ask_json(prompt, images, test3b.SCHEMA, labels=labels, system=test3b.SYSTEM)
            except openai.BadRequestError as e:  # e.g. the content filter refusing an image: an invalid answer (Test 3 rule: one retry, then scored wrong), not a crash
                print(f"{arm} {p['key']}: request refused ({str(e)[:120]})", flush=True)
                raise ValueError(str(e)) from e
            if isinstance(a, dict):
                a["reason"] = f"P1: {a.get('photo1_damage', '')} | P2: {a.get('photo2_damage', '')} | DIFF: {a.get('differences', '')}"
        spent[0] += test3.dollars((a.get("_usage") if isinstance(a, dict) else None) or {})
        return a
    return ask


def run_paid(arms, todo, spent, t):
    os.environ["REWALK_VLM_DETAIL"] = "high"
    old_setting = test3.setting
    test3.setting = lambda model: {"REWALK_VLM_REASONING": "high"}  # Luna, high reasoning, for every arm
    try:
        for arm in arms:
            test3.run_model(arm, 1, todo, ask=make_ask(arm, spent, t), cache=CACHE)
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
    """Most right on the 100; a tie goes to the simpler arm (A1 < A2 < A4)."""
    return min(totals, key=lambda a: (-totals[a], SIMPLER[a]))


def money(done):
    return sum(test3.dollars(r["usage"]) for r in done.values())


# --- figures ---

def style():
    plt.rcParams.update({"figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "text.color": INK, "axes.labelcolor": MUTED,
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#c9c8c2", "axes.spines.top": False, "axes.spines.right": False,
                         "font.size": 10, "axes.grid": True, "grid.color": "#e6e5e0", "grid.linewidth": 0.6, "axes.axisbelow": True})


def fig_strips(pairs_by_key, ids, rk, t):
    """One strip per category: 3 photos (a fixed random pick, seed 0) x [Photo 1 warped, Photo 2, raw heat map on a fixed 0-RAW_MAX scale, the areas above T]."""
    pick = [ids[i] for i in np.random.default_rng(0).permutation(len(ids))[:3]]
    for cat in ALL_CATS:
        ds = [(pid, prepare(pairs_by_key[f"{pid}|{cat}"])) for pid in pick]
        ratios = [d["new"].height / d["new"].width for _, d in ds]
        height = 3 * sum(ratios) + 0.9
        fig = plt.figure(figsize=(12, height))
        gs = fig.add_gridspec(3, 4, height_ratios=ratios, hspace=0.04, wspace=0.03, left=0.01, right=0.99, top=1 - 0.75 / height, bottom=0.01)
        for r, (pid, d) in enumerate(ds):
            row = rk[f"{pid}|{cat}"]
            heat = cm.overlay(d["new"], d["raw"] / RAW_MAX)
            for c, (title, im) in enumerate([("Photo 1 (report photo, warped)", d["warped"]), ("Photo 2 (new)", d["new"]),
                                             (f"raw change map (0 to {RAW_MAX}), highest {row['max_raw']:.2f}", heat), (f"areas above T = {t:.2f}", cm.outline(d["new"], row["boxes"]))]):
                ax = fig.add_subplot(gs[r, c])
                ax.imshow(im)
                ax.set_axis_off()
                if r == 0:
                    ax.set_title(title, fontsize=10, color=MUTED)
                elif c >= 2:
                    ax.text(0.02, 0.97, title, transform=ax.transAxes, color="white", fontsize=8, va="top", bbox={"facecolor": "black", "alpha": 0.55, "pad": 2, "edgecolor": "none"})
                if c == 0:
                    ax.text(0.02, 0.03, f"{pid}: {d['inliers']} inliers" + ("" if d["used"] else ", fallback"), transform=ax.transAxes, color="white", fontsize=9,
                            bbox={"facecolor": "black", "alpha": 0.55, "pad": 2, "edgecolor": "none"})
                if c == 3 and not row["boxes"]:
                    ax.text(0.5, 0.5, "no area above T", transform=ax.transAxes, color="white", fontsize=11, ha="center", bbox={"facecolor": "black", "alpha": 0.55, "pad": 3, "edgecolor": "none"})
        fig.suptitle(f"{cat}: the report photo vs its AI-edited photo", x=0.01, ha="left", fontsize=12, y=1 - 0.08 / height)
        fig.savefig(FIG / f"strip_{cat}.png", dpi=80)
        plt.close(fig)
    return pick


def fig_minor(pairs_by_key, ids, rk, t, missed):
    """Minor vs same on the raw scale, for the minor pairs Test 3b missed (the first 4 by id): [Photo 1 warped, Photo 2 (minor), raw map of minor, areas above T, raw map of the same redraw]."""
    pick = [i for i in ids if i in missed][:4] or ids[:4]
    ds = [(pid, prepare(pairs_by_key[f"{pid}|minor"]), prepare(pairs_by_key[f"{pid}|same"])) for pid in pick]
    ratios = [d["new"].height / d["new"].width for _, d, _ in ds]
    height = 14 / 5 * sum(ratios) + 0.9 + 0.3 * len(ds)
    fig = plt.figure(figsize=(14, height))
    gs = fig.add_gridspec(len(ds), 5, height_ratios=ratios, hspace=0.18, wspace=0.03, left=0.01, right=0.99, top=1 - 0.75 / height, bottom=0.01)
    for r, (pid, d, d_same) in enumerate(ds):
        m, s_ = rk[f"{pid}|minor"], rk[f"{pid}|same"]
        cols = [("Photo 1 (report, warped)", d["warped"]), ("Photo 2: MINOR edit", d["new"]), (f"raw map: minor, highest {m['max_raw']:.2f}", cm.overlay(d["new"], d["raw"] / RAW_MAX)),
                (f"areas above T = {t:.2f}: minor", cm.outline(d["new"], m["boxes"])), (f"raw map: SAME redraw, highest {s_['max_raw']:.2f}", cm.overlay(d_same["new"], d_same["raw"] / RAW_MAX))]
        for c, (title, im) in enumerate(cols):
            ax = fig.add_subplot(gs[r, c])
            ax.imshow(im)
            ax.set_axis_off()
            ax.set_title(f"{pid} | {title}", fontsize=8, color=MUTED)
    fig.suptitle(f"Minor pairs Test 3b missed: the raw change map on the minor edit and on the unchanged redraw (same scale, 0 to {RAW_MAX}; T = {t:.2f})", x=0.01, ha="left", fontsize=11, y=1 - 0.08 / height)
    fig.savefig(FIG / "minor_vs_same.png", dpi=80)
    plt.close(fig)


def fig_auroc(table):
    """table: {level: {stat: (auroc, lo, hi)}} -> one bar chart with 95% ranges."""
    fig, ax = plt.subplots(figsize=(8, 5))
    levels = list(table)
    stats = [("top_raw", "top-area score, raw 1 - cosine", "#eb6834"), ("max_raw", "highest raw patch", "#1baf7a"), ("top_scaled", "top-area score, scaled 0-1 per pair", "#2a78d6")]
    for j, (stat, label, col) in enumerate(stats):
        x = np.arange(len(levels)) + (j - 1) * 0.27
        v = np.array([table[l][stat] for l in levels])
        ax.bar(x, v[:, 0], 0.25, color=col, label=label)
        ax.errorbar(x, v[:, 0], yerr=[v[:, 0] - v[:, 1], v[:, 2] - v[:, 0]], fmt="none", ecolor=INK, elinewidth=1, capsize=3)
        for xi, vi in zip(x, v[:, 0]):
            ax.text(xi, 1.02, f"{vi:.2f}", ha="center", fontsize=8, color=INK)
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
    fig, axes = plt.subplots(1, 2 if ladder else 1, figsize=(11 if ladder else 6, 4.2), squeeze=False)
    for ax, data, title in [(axes[0, 0], series, "The AI's own edits (same is the false-alarm rate)")] + ([(axes[0, 1], ladder, "Ladder: the severe edit blended into same")] if ladder else []):
        for k, (arm, d) in enumerate(data.items()):
            xs = list(d)
            rate = np.array([d[x].mean() for x in xs])
            lohi = np.array([np.percentile(d[x][DRAWS].mean(1), [2.5, 97.5]) for x in xs])
            ax.errorbar(np.arange(len(xs)) + (k - (len(data) - 1) / 2) * 0.06, rate, yerr=[rate - lohi[:, 0], lohi[:, 1] - rate], color=COLOR[arm], marker=MARK[arm], ms=6, lw=1.5, capsize=3, label=arm)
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
    """What the full paid run still costs, as table rows. Tokens per call: an arm's own average once it has answers, else A0's (so an underestimate for A2 and A4,
    which send more images). The ladder's best arm is not known yet: it is priced at the dearest arm so far."""
    per = lambda d: (sum(r["usage"]["tokens_in"] for r in d.values()) / len(d), sum(r["usage"]["tokens_out"] for r in d.values()) / len(d)) if d else None
    a0 = per(done["A0"])
    arm_t = {a: per(done[a]) or a0 for a in ARMS}
    dear = max(arm_t.values(), key=lambda x: test3.dollars({"tokens_in": x[0], "tokens_out": x[1]}))
    items = [(a, n_scored - len(done[a]), arm_t[a]) for a in ARMS] + [("ladder, A0", n_ladder - len(cached("ladder_A0")), a0), ("ladder, best arm (priced at the dearest arm)", n_ladder, dear)]
    rows = [[n, c, f"{c * t[0]:,.0f}", f"{c * t[1]:,.0f}", f"${test3.dollars({'tokens_in': c * t[0], 'tokens_out': c * t[1]}):.3f}"] for n, c, t in items]
    tot = [sum(x[1] for x in rows), sum(c * t[0] for _, c, t in items), sum(c * t[1] for _, c, t in items)]
    return rows + [["**all**", tot[0], f"{tot[1]:,.0f}", f"{tot[2]:,.0f}", f"**${test3.dollars({'tokens_in': tot[1], 'tokens_out': tot[2]}):.3f}**"]]


def minor_misses(done, ids):
    """Every minor pair an arm did not answer "worse", with Luna's own differences text."""
    out = []
    for arm, d in done.items():
        for i in ids:
            a = d.get(f"{i}|minor")
            if a and a["verdict"] != "worse":
                out.append([arm, i, a["verdict"], a["reason"].split("DIFF: ")[-1].replace("|", "/").replace("\n", " ")])
    return out


def write_summary(rows, t, auroc_rows, regions_rows, hits, align_stats, extra):
    s = ["# Test 4: a classic-vision change map to guide Luna", "",
         "Rules: plan.md, \"Test 4 rules\" and its \"Amendment (2026-12-01 ...)\" (raw-score regions above T; arm A3 replaced by A4, a zoom grid). 100 scored Dallas pairs "
         "(minor, moderate, severe, repaired) plus the 25 \"same\" pairs as a check only. 95% ranges are from resampling the 25 photos (2000 draws, seed 0). The free parts "
         "(maps, AUROC, ladder images) make no API call.", ""]
    s += ["## Alignment (LightGlue + DISK, RANSAC homography; fewer than 15 inliers or a degenerate warp falls back to the enlarged photo)", ""]
    s += table(["category", "pairs", "homography used", "fallback", "inliers: median (min-max)", "warped area covers (min)"], align_stats)
    s += ["", f"All 125 pairs: {sum(r['used_homography'] for r in rows)} used the homography, {sum(not r['used_homography'] for r in rows)} fell back. "
          "Developer choices the rules leave open: RANSAC distance 4 px; \"degenerate\" = a folded or mirrored warp, or one that covers under 60% of the new frame.", ""]
    s += [f"## Regions: T = {t:.4f}", "",
          "T is the 95th percentile, over the 25 \"same\" pairs, of each pair's highest raw patch score. It is set on those check-only pairs, so about 1 to 2 of the 25 \"same\" "
          "pairs get a region by construction. A region is a connected area with raw score above T, at least 2 x 2 patches, padded 15%, top 3 by mean raw score; "
          "a pair with no region gets no close-ups in A2 (it is the same request as A1).", ""]
    s += table(["category", "pairs with a region", "regions per pair (mean)"], regions_rows) + [""]
    s += ["## Vision-only baseline: the change map as a detector (no model)", "",
          "AUROC of each category against the 25 \"same\" pairs (0.5 = chance). \"Raw top area\": the unscaled mean of 1 - cosine over the top area of the first rule (the 0-1 scaled map "
          "above its 90th percentile). \"Highest raw patch\": the number T is made from. \"Scaled\": the 0-1 scaling per pair, which measures how peaked a map is, not how big the change is.", ""]
    s += table(["against same", "raw top area (95%)", "highest raw patch (95%)", "scaled (95%)"], auroc_rows) + [""]
    cat_rows = []
    for c in ALL_CATS:
        r = [x for x in rows if x["category"] == c]
        cat_rows.append([c] + [f"{np.mean([x[k] for x in r]):.3f}" for k in ("top_raw", "max_raw", "mean_raw", "top_scaled")])
    s += ["Mean score by category:", ""] + table(["category", "raw top area", "highest raw patch", "whole map, raw", "scaled top area"], cat_rows) + [""]
    s += ["Where the regions fall (a rough check). The edit mask is the change map between the \"same\" photo and the edit, above its 80th percentile (20% of patches by construction, "
          "so a random patch is inside it 20% of the time). The score is the share of a region's patches inside the mask, over the pairs that have a region.", ""]
    s += table(["edit", "pairs with a region", "area 1 in mask", "top 3 areas in mask"], hits) + [""]
    s += OBSERVATIONS + extra
    (OUT / "summary.md").write_text("\n".join(s) + "\n", encoding="utf-8")


OBSERVATIONS = [
    "## What the figures show (looked at by eye, 2026-12-01; figures/strip_<category>.png with 3 photos each: p046_1, p020_1, p041_1; figures/minor_vs_same.png)", "",
    "- **The raw map on one fixed scale (0 to 0.8)** shows real structure on the larger edits: the heat follows the cracked and spalled concrete, the rust and the drips on severe and "
    "moderate pairs. On minor pairs it is weak and scattered; on the \"same\" redraws it is weak and diffuse.",
    "- **Minor pairs Test 3b missed** (minor_vs_same.png, 4 photos): the highest raw patch is 0.60 to 0.70 on the minor edit against 0.39 to 0.59 on its \"same\" redraw, and by eye "
    "the hottest spot sits at or next to the new damage in all 4. So the raw score does lean the right way, but only a little.",
    "- **T is high.** The highest patch of 5% of the \"same\" redraws is already large, so T is above the highest patch of every minor and severe pair shown here (0.54 to 0.76). "
    "Few pairs get a region at all (see the table above), so A2 sends close-ups only for a few moderate, severe and repaired pairs, and no minor pair; for every other pair A2 is the A1 request. "
    "That is what the amended rule gives; no change was made after seeing this.",
    "- **Alignment:** with fewer than 15 matches (most severe and repaired pairs) the map compares the enlarged photo with the redraw unaligned, and the redraw is often shifted or "
    "zoomed by tens of pixels even for \"same\", so part of the heat there is misalignment, not damage.",
    "- **Ladder images** (checked on two photos): the severe edit fades in as expected; where the severe edit also changed the shape of the item (the column), the blend shows faint double edges.", ""]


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
    ids = sorted({p["id"] for p in todo})
    by_key = {p["key"]: p for p in todo}
    keyrows = test3.read_csv(DATA / "answer_key.csv")

    # free: the 125 maps, T and the regions
    rows = []
    for n, p in enumerate(todo, 1):
        rows.append(map_row(p, prepare(p, args.fresh)))
        if n % 25 == 0:
            print(f"maps {n}/125", flush=True)
    t = threshold(rows)
    add_regions(rows, t)
    rk = {r["key"]: r for r in rows}
    print(f"T = {t:.4f}", flush=True)
    regions_rows = [[c, f"{sum(x['n_regions'] > 0 for x in rows if x['category'] == c)}/25", f"{np.mean([x['n_regions'] for x in rows if x['category'] == c]):.2f}"] for c in ALL_CATS]

    # free: alignment stats, AUROC, where the regions fall
    align_stats = []
    for c in ALL_CATS + ["all"]:
        r = [x for x in rows if c in (x["category"], "all")]
        inl = [x["inliers"] for x in r]
        align_stats.append([c, len(r), sum(x["used_homography"] for x in r), sum(not x["used_homography"] for x in r),
                            f"{np.median(inl):.0f} ({min(inl)}-{max(inl)})", f"{min(x['valid_frac'] for x in r):.2f}"])
    auroc_rows, au_csv, au_fig = [], [], {}
    stats = ("top_raw", "max_raw", "top_scaled")
    for lvl in LEVELS + ["repaired"]:
        au_fig[lvl] = {}
        for stat in stats:
            pos, neg = (np.array([rk[f"{i}|{c}"][stat] for i in ids]) for c in (lvl, "same"))
            a, boot = auroc(pos, neg), auroc(pos[DRAWS], neg[DRAWS])
            au_fig[lvl][stat] = (float(a), *np.percentile(boot, [2.5, 97.5]))
            au_csv.append([lvl, stat, f"{a:.4f}", f"{au_fig[lvl][stat][1]:.4f}", f"{au_fig[lvl][stat][2]:.4f}"])
        auroc_rows.append([lvl] + [f"{au_fig[lvl][s][0]:.2f} ({au_fig[lvl][s][1]:.2f}-{au_fig[lvl][s][2]:.2f})" for s in stats])
    masks, hits = {}, []
    for lvl in LEVELS:
        p1, p3 = [], []
        for i in ids:
            same_row = next(r for r in keyrows if r["report_photo"] == i and r["category"] == "same")
            lvl_row = next(r for r in keyrows if r["report_photo"] == i and r["category"] == lvl)
            mask, _, _ = edit_mask(DATA / same_row["photo"], DATA / lvl_row["photo"], f"{i}|edit_{lvl}", args.fresh)
            masks[i, lvl] = mask
            cells = rk[f"{i}|{lvl}"]["cells"]
            if cells:
                p1.append(mask[cells[0]].mean())
                p3.append(mask[np.any(cells, 0)].mean())
        hits.append([lvl, f"{len(p1)}/25"] + [f"{np.mean(v):.2f}" if v else "-" for v in (p1, p3)])
    print("edit masks done", flush=True)

    # free: the ladder images
    n_ladder = make_ladder(keyrows, {i: masks[i, "severe"] for i in ids})
    print(f"ladder images: {n_ladder}", flush=True)

    # paid (only with --go)
    spent = [cached_spend()]
    if args.go:
        subset = todo[:args.limit] if args.limit else todo
        print(f"Luna spend so far (cache) ${spent[0]:.3f}; cap ${CAP:.2f}", flush=True)
        run_paid(args.arms, subset, spent, t)
        if not args.limit and set(args.arms) == set(ARMS) and all(complete(cached(a), todo) for a in ARMS):  # only a run that was asked for every arm
            totals = {a: sum(vec(cached(a), c, ids).sum() for c in test3.CATS) for a in ARMS}
            best = best_arm(totals)
            print("right on the 100:", totals, "-> best", best, flush=True)
            run_paid(["ladder_A0", f"ladder_{best}"], ladder_pairs(), spent, t)
        print(f"Luna spend now ${spent[0]:.3f}", flush=True)

    # the answers that exist, scored
    extra, done, series = [], {"A0": json.loads(A0_CACHE.read_text(encoding="utf-8"))}, {}
    for a in ARMS:
        done[a] = cached(a)
    extra += ["## The arms (Luna, high reasoning, high detail, one run each)", "",
              "A0 is Test 3b as cached (Photo 1 enlarged, not aligned). A1: aligned. A2: aligned + close-ups of the regions above T. A4: aligned + a 2 x 2 zoom grid (no change map).", ""]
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
            n, u = usage(done[a])
            valid = sum(r["verdict"] is not None for r in done[a].values())
            extra.append(f"- **{a}:** {n} answers ({valid} valid), {u['tokens_in'] / n:.0f} tokens in and {u['tokens_out'] / n:.0f} out per answer, "
                         f"{u['seconds'] / n:.1f} s per answer, ${money(done[a]) / n:.4f} per answer, ${money(done[a]):.3f} in all" + ("" if complete(done[a], todo) else " (not complete: a partial run)") + ".")
    if complete(done["A1"], todo) and complete(done["A2"], todo):
        same_req = [q["key"] for q in todo if rk[q["key"]]["n_regions"] == 0]
        diff = [k for k in same_req if done["A1"][k]["verdict"] != done["A2"][k]["verdict"]]
        extra += ["", f"Luna's own run-to-run noise: A2 sent exactly the A1 request on {len(same_req)} of 125 pairs (no region above T). On those, A1 and A2 gave a different verdict on "
                  f"{len(diff)} pairs ({', '.join(diff) or 'none'}). So differences of a few answers between arms are within what one repeat of the same request gives."]
    if not all(complete(done[a], todo) for a in ARMS):
        extra += ["", "Still to pay for the full run (tokens from the answers so far, see the function `estimate`):", ""] + table(["part", "calls", "tokens in", "tokens out", "dollars"], estimate(done))
    extra += ["", f"Alignment fallbacks (all arms use the same maps): {sum(not r['used_homography'] for r in rows)} of 125 pairs. Luna spend for Test 4 in the cache: ${spent[0]:.3f} "
              f"(cap ${CAP:.2f}); a 5-call A2 smoke test with the first rules ($0.004) was made earlier and discarded.", ""]
    if len(full) == 4:
        best = best_arm({a: sum(vec(done[a], c, ids).sum() for c in test3.CATS) for a in ARMS})
        extra += [f"Best arm by the rule (most right on the 100, a tie to the simpler A1 < A2 < A4): **{best}**.", ""]
        series = {a: {c: vec(done[a], c, ids, "worse") for c in ["same"] + LEVELS} for a in ["A0"] + list(ARMS)}
        ladder_series, lp = {}, ladder_pairs()
        for arm in ("ladder_A0", f"ladder_{best}"):
            d = cached(arm)
            if complete(d, lp):
                nm = arm.removeprefix("ladder_")
                ladder_series[nm] = {"same": series[nm]["same"], **{f"{a:.2f}": vec(d, f"a{round(a * 100):02d}", ids, "worse") for a in ALPHAS}, "severe": series[nm]["severe"]}
                n, u = usage(d)
                extra.append(f"- **ladder, {nm}:** {n} answers, {u['tokens_in'] / n:.0f} tokens in and {u['tokens_out'] / n:.0f} out per answer, {u['seconds'] / n:.1f} s, ${money(d):.3f} in all.")
        if ladder_series:
            extra += ["", "## Severity ladder: share answered \"worse\" (expected: worse; \"same\" is the false-alarm rate)", ""]
            trs = [[nm] + [f"{v[x].mean():.2f} ({np.percentile(v[x][DRAWS].mean(1), 2.5):.2f}-{np.percentile(v[x][DRAWS].mean(1), 97.5):.2f})" for x in v] for nm, v in ladder_series.items()]
            extra += table(["arm"] + [f"alpha {x}" if x[0].isdigit() else x for x in next(iter(ladder_series.values()))], trs) + [""]
            extra += ["Minor and moderate (the AI's own small edits), share answered \"worse\", per arm: " + "; ".join(f"{a} {series[a]['minor'].mean():.2f} and {series[a]['moderate'].mean():.2f}" for a in series) + ".", ""]
        fig_detection({a: series[a] for a in series}, ladder_series)
    misses = minor_misses({a: d for a, d in done.items() if complete(d, todo)}, ids)
    if misses:
        extra += ["## Every miss on minor (answer other than \"worse\"), with Luna's differences text", ""] + table(["arm", "photo", "answer", "Luna's differences"], misses) + [""]
    arms_all = ["A0"] + list(ARMS)
    with open(OUT / "per_pair.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", "category", "expected"] + [f"{a}_verdict" for a in arms_all])
        for p in todo:
            w.writerow([p["key"], p["category"], p["expected"]] + [done[a].get(p["key"], {}).get("verdict", "") for a in arms_all])
    with open(OUT / "maps.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", "category", "inliers", "used_homography", "valid_frac", "max_raw", "mean_raw", "top_raw", "top_scaled", "n_regions", "boxes"])
        for r in rows:
            w.writerow([r["key"], r["category"], r["inliers"], r["used_homography"], f"{r['valid_frac']:.3f}", f"{r['max_raw']:.4f}", f"{r['mean_raw']:.4f}", f"{r['top_raw']:.4f}",
                        f"{r['top_scaled']:.4f}", r["n_regions"], json.dumps(r["boxes"])])
    with open(OUT / "auroc.csv", "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["level", "score", "auroc", "lo95", "hi95"]] + au_csv)
    write_summary(rows, t, auroc_rows, regions_rows, hits, align_stats, extra)
    fig_auroc(au_fig)
    fig_strips(by_key, ids, rk, t)
    fig_minor(by_key, ids, rk, t, {i for i in ids if done["A0"][f"{i}|minor"]["verdict"] != "worse"})
    print("wrote", OUT / "summary.md")


if __name__ == "__main__":
    main()
