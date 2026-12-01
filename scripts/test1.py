"""Test 1: which embedder retrieves best, and which picker (first choice, LightGlue, VLM) makes the best final pick.

Rules: plan.md, "Test 1 rules (fixed before running, 2026-11-30)". Run from the repo root: `uv run python scripts/test1.py`.
Everything slow is cached under runs/test1_cache/ (gitignored), so a second run reads the caches and calls no API.
A missing cached answer stops the script unless you pass --allow-api. The gallery comes from the old reader (near_dup=False).
Outputs go to results/test1/ (names and ids only, no images).
"""
import csv
import hashlib
import json
import random
import sys
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rewalk import llm, match, pdf, photos  # noqa: E402

CACHE = ROOT / "runs" / "test1_cache"
OUT = ROOT / "results" / "test1"
PDF = ROOT / "data" / "reports" / "meridian_2018" / "report.pdf"
LEVELS = ["aligned", "mild", "hard"]
NEG_SKIP = {"meridian_2018", "payne_2018"}
N_NEG = 20
SAME_PICTURE = 0.95  # 32x24 grayscale correlation above this means the same picture
ALLOW_API = "--allow-api" in sys.argv  # ponytail: without it, a missing cached answer stops the script instead of calling the API
# The picker prompt Test 1 and Test 1b ran with, frozen here: rewalk/match.py's VLM_PROMPT became the clearer Test 1c prompt.
VLM_PROMPT_OLD = """Image 1 is a new photo of a building. Images 2 to {n} are candidate photos from an older report, numbered 1 to {k}. Which candidate shows the same building element in the same place as image 1? The item may have changed (damage, repair) and the camera may have moved a little. Answer with the candidate's number, or 0 if none of them shows it."""


# ---------- scoring (pure functions, tested in tests/test_test1.py) ----------

def is_right(pick, acceptable):
    """pick: a report photo id or None. acceptable: set of ids for a real photo, None for a decoy or negative."""
    return pick is None if acceptable is None else pick in acceptable


def best_cutoff(rows):
    """rows: (score, pick, acceptable). A pick counts only when score >= cutoff, else it is "no match".
    Returns the cutoff with the most right picks. On a tie, the midpoint of the tied range (the widest range if there are
    several). Ranges that run to infinity use their finite end (all picks kept: the lowest score; none kept: the highest + 0.01)."""
    scores = sorted({s for s, _, _ in rows})

    def right(c):
        return sum(is_right(p if s >= c else None, a) for s, p, a in rows)
    # a cutoff c in (scores[i-1], scores[i]] keeps the picks with score >= scores[i]; region 0 is (-inf, scores[0]], the last is (scores[-1], inf)
    reps = [scores[0]] + [(a + b) / 2 for a, b in zip(scores, scores[1:])] + [scores[-1] + 0.01]
    counts = [right(c) for c in reps]
    top = max(counts)
    runs, i = [], 0
    while i < len(reps):
        if counts[i] == top:
            j = i
            while j + 1 < len(reps) and counts[j + 1] == top:
                j += 1
            runs.append((i, j))
            i = j + 1
        else:
            i += 1
    n = len(scores)

    def span(run):
        lo = scores[run[0] - 1] if run[0] > 0 else None
        hi = scores[run[1]] if run[1] < n else None
        return lo, hi
    bounded = [r for r in runs if None not in span(r)]
    if bounded:
        lo, hi = span(max(bounded, key=lambda r: span(r)[1] - span(r)[0]))
        c = (lo + hi) / 2
    else:  # ponytail: a range open at one end (everything kept, or nothing kept) just uses its finite end
        lo, hi = span(runs[0])
        c = hi if hi is not None else lo + 0.01 if lo is not None else scores[0]
    return round(c, 4) if right(round(c, 4)) == top else c


def pick_with_cutoff(pick, score, cutoff):
    return pick if score >= cutoff else None


# ---------- gallery and answer keys ----------

def thumb(im):
    v = np.asarray(im.convert("L").resize((32, 24)), dtype=float).ravel()
    v = v - v.mean()
    return v / (np.linalg.norm(v) + 1e-9)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_gallery():
    """Read the Meridian PDF once (cached); returns (list of photo dicts, list of PIL images)."""
    done = CACHE / "report" / "gallery.json"
    if not done.exists():
        print("Reading the Meridian PDF ...", flush=True)
        rep = pdf.read_report(PDF, CACHE / "report", near_dup=False)  # the old reader: the caches and the cutoffs were made on it
        done.write_text(json.dumps({"date": rep["date"], "photos": [{k: p[k] for k in ("id", "path", "source_sha256")} for p in rep["photos"]]}), encoding="utf-8")
    gal = json.loads(done.read_text(encoding="utf-8"))["photos"]
    return gal, [Image.open(CACHE / "report" / p["path"]).convert("RGB") for p in gal]


def near_duplicate_groups(gal, gal_thumbs):
    """Union-find over the report photos: same source_sha256 or thumbnail correlation above 0.95. Returns {id: set of ids}."""
    parent = list(range(len(gal)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    corr = gal_thumbs @ gal_thumbs.T
    for i in range(len(gal)):
        for j in range(i + 1, len(gal)):
            if gal[i]["source_sha256"] == gal[j]["source_sha256"] or corr[i, j] > SAME_PICTURE:
                parent[find(i)] = find(j)
    members = {}
    for i in range(len(gal)):
        members.setdefault(find(i), set()).add(gal[i]["id"])
    return {gal[i]["id"]: members[find(i)] for i in range(len(gal))}


def acceptable_ids(old_path, gal, gal_thumbs, groups):
    """The report photo ids that are the same picture as the file at old_path (relative to the repo), with their near-duplicates."""
    full = ROOT / old_path
    sha, t = sha256(full), thumb(Image.open(full))
    hits = [p["id"] for p, g in zip(gal, gal_thumbs @ t) if sha in p.get("source_sha256s", [p["source_sha256"]]) or g > SAME_PICTURE]  # Test 1b's reader merges copies and lists all their hashes
    return set().union(*(groups[h] for h in hits)) if hits else set()


def negative_pool():
    return sorted(p for d in sorted((ROOT / "data" / "old_photos").iterdir()) if d.name not in NEG_SKIP
                  for p in d.glob("*.jpeg"))


def choose_negatives():
    return random.Random(0).sample(negative_pool(), N_NEG)  # ponytail: picks may include a non-photo such as a key map; the rule says random


def build_queries(gal, gal_thumbs, groups, negatives):
    """One dict per query photo: role is 'cal' (set_1 and negatives) or 'scored' (set_2, set_3)."""
    qs, accept = [], {}
    for folder in (ROOT / "data" / "test_set", ROOT / "data" / "test_set_v3"):
        for r in csv.DictReader(open(folder / "answer_key.csv", encoding="utf-8")):
            level = r.get("level") or "aligned"  # the v2 key has no level column
            photo = r["photo"].split("/", 1)[1] if level != "aligned" else r["photo"]  # "set_1/x.jpg" in every level
            real = r["report_photo"] != "none"
            acc = None
            if real:
                acc = set()
                for old in [r["report_photo"]] + [x for x in r["also_matches"].split(";") if x]:
                    if old not in accept:
                        accept[old] = acceptable_ids(old, gal, gal_thumbs, groups)
                    acc |= accept[old]
                if not acc:
                    sys.exit(f"RULE IMPOSSIBLE: no report photo is the same picture as {old} ({r['photo']}).")
            qs.append({"key": f"{level}/{photo}", "level": level, "photo": photo, "path": folder / r["photo"],
                       "role": "cal" if photo.startswith("set_1/") else "scored", "acceptable": acc,
                       "edit": r["expected_verdict"] if real else "decoy", "report_photo": r["report_photo"],
                       "also_matches": r["also_matches"], "item_id": r["item_id"]})
    for p in negatives:
        qs.append({"key": f"neg/{p.parent.name}/{p.name}", "level": "neg", "photo": p.name, "path": p, "role": "cal",
                   "acceptable": None, "edit": "negative", "report_photo": "none", "also_matches": "", "item_id": ""})
    return qs


# ---------- cached model work ----------

def jload(name):
    f = CACHE / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def jsave(name, data):
    (CACHE / name).write_text(json.dumps(data), encoding="utf-8")


def embed_all(name, images, keys):
    """Unit vectors of all images, cached per model."""
    f = CACHE / f"emb_{name}.npz"
    if f.exists():
        z = np.load(f)
        if list(z["keys"]) == keys:
            return z["vecs"]
    print(f"Embedding with {name} ...", flush=True)
    vecs = match.EMBEDDERS[name](images)
    match.free()
    np.savez(f, keys=np.array(keys), vecs=vecs)
    return vecs


def lightglue_counts(wanted, qimg, gimg):
    """wanted: list of (query key, gallery id). Returns {"qkey|gid": inliers}, running LightGlue only on what is not cached."""
    cache = jload("lightglue.json")
    todo = [(q, g) for q, g in wanted if f"{q}|{g}" not in cache]
    if todo:
        print(f"LightGlue on {len(todo)} pairs ...", flush=True)
        counts = match.lightglue_inliers([(qimg[q], gimg[g]) for q, g in todo])
        cache.update({f"{q}|{g}": n for (q, g), n in zip(todo, counts)})
        jsave("lightglue.json", cache)
    return cache


def vlm_picks(queries, tops, qimg, gimg):
    """The VLM's choice (0..5) for each scored query, cached by query + candidate ids."""
    cache = jload("vlm.json")
    for q in queries:
        ids = tops[q["key"]]
        k = f"{q['key']}|{','.join(ids)}"
        if k not in cache:
            if not ALLOW_API:
                sys.exit(f"The cache has no VLM answer for {k}, and this would call the API. Re-run with --allow-api if you mean that.")
            ans = llm.ask_json(VLM_PROMPT_OLD.format(n=len(ids) + 1, k=len(ids)), [qimg[q["key"]]] + [gimg[g] for g in ids], match.VLM_SCHEMA)
            cache[k] = ans
            jsave("vlm.json", cache)
            print(f"  VLM {len(cache)}: {q['key']} -> {ans['choice']}", flush=True)
    return cache


# ---------- reporting ----------

def pct(n, d):
    return f"{n}/{d} ({100 * n / d:.1f}%)" if d else "-"


def md_table(header, rows):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def groups_of(rows):
    """(label, rows) pairs: by level, mild+hard, all scored."""
    out = [(lv, [r for r in rows if r["level"] == lv]) for lv in LEVELS]
    return out + [("mild+hard", [r for r in rows if r["level"] != "aligned"]), ("all scored", rows)]


def by_edit(rows):
    return [(e, [r for r in rows if r["edit"] == e]) for e in ("same", "worse", "repaired", "decoy")]


def rate(rows, col, real_only=False):
    rows = [r for r in rows if r["real"]] if real_only else rows
    return pct(sum(r[col] for r in rows), len(rows))


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    negatives = choose_negatives()
    neg_lines = [p.relative_to(ROOT).as_posix() for p in negatives]
    (OUT / "negatives.txt").write_text("\n".join(neg_lines) + "\n", encoding="utf-8")
    print("Negatives:\n  " + "\n  ".join(neg_lines))

    gal, gimgs = load_gallery()
    gal_thumbs = np.stack([thumb(im) for im in gimgs])
    groups = near_duplicate_groups(gal, gal_thumbs)
    n_groups = len({frozenset(g) for g in groups.values()})
    biggest = max(len(g) for g in groups.values())
    print(f"Gallery: {len(gal)} photos in {n_groups} near-duplicate groups (largest {biggest})")

    qs = build_queries(gal, gal_thumbs, groups, negatives)
    qimg = {q["key"]: photos.load_image(q["path"]) for q in qs}
    gid = [p["id"] for p in gal]
    gimg = dict(zip(gid, gimgs))
    scored = [q for q in qs if q["role"] == "scored"]
    cal = [q for q in qs if q["role"] == "cal"]
    print(f"{len(cal)} calibration photos ({len(cal) - N_NEG} set_1 + {N_NEG} negatives), {len(scored)} scored photos")

    # ----- step 1: each embedder -----
    names = ["clip", "dinov2", "megaloc"]  # Test 1 is fixed to these three; Test 1b adds siglip2 to match.EMBEDDERS
    keys = gid + [q["key"] for q in qs]
    for name in names:
        vecs = embed_all(name, gimgs + [qimg[q["key"]] for q in qs], keys)
        sims = vecs[len(gal):] @ vecs[:len(gal)].T
        order = np.argsort(-sims, axis=1)[:, :match.TOP_K]
        for i, q in enumerate(qs):
            q[name] = {"top": [gid[j] for j in order[i]], "scores": [float(sims[i, j]) for j in order[i]]}
    cutoffs = {}
    cal_rows = []
    for name in names:
        cutoffs[name] = best_cutoff([(q[name]["scores"][0], q[name]["top"][0], q["acceptable"]) for q in cal])
        for q in qs:
            top1, s = q[name]["top"][0], q[name]["scores"][0]
            q[name]["pick"] = pick_with_cutoff(top1, s, cutoffs[name])
            q[name]["right"] = is_right(q[name]["pick"], q["acceptable"])
            q[name]["top1_ok"] = q["acceptable"] is not None and top1 in q["acceptable"]
            q[name]["top5_ok"] = q["acceptable"] is not None and bool(set(q[name]["top"]) & q["acceptable"])
    for q in qs:
        q["real"] = q["acceptable"] is not None
        for name in names:
            q[f"{name}_top1"], q[f"{name}_top5"], q[f"{name}_right"] = q[name]["top1_ok"], q[name]["top5_ok"], q[name]["right"]
    mh = [q for q in scored if q["level"] != "aligned"]
    best = max(names, key=lambda n: (sum(q[f"{n}_top5"] for q in mh if q["real"]), sum(q[f"{n}_top1"] for q in mh if q["real"])))
    print("Cutoffs (first choice):", cutoffs, "| best embedder:", best)

    # ----- step 2: pickers on the best embedder's top 5 -----
    tops = {q["key"]: q[best]["top"] for q in qs}
    counts = lightglue_counts([(q["key"], g) for q in cal + scored for g in tops[q["key"]]], qimg, gimg)
    for q in cal + scored:
        c = [counts[f"{q['key']}|{g}"] for g in tops[q["key"]]]
        b = int(np.argmax(c))
        q["lg"] = {"pick": tops[q["key"]][b], "count": c[b], "counts": c}
    lg_cutoff = best_cutoff([(q["lg"]["count"], q["lg"]["pick"], q["acceptable"]) for q in cal])
    print("LightGlue cutoff:", lg_cutoff)
    answers = vlm_picks(scored, tops, qimg, gimg)
    for q in scored:
        a = answers[f"{q['key']}|{','.join(tops[q['key']])}"]
        q["vlm_pick"] = tops[q["key"]][a["choice"] - 1] if a["choice"] else None
        q["first_pick"] = q[best]["pick"]
        q["lg_pick"] = pick_with_cutoff(q["lg"]["pick"], q["lg"]["count"], lg_cutoff)
        for p in ("first", "lg", "vlm"):
            q[f"{p}_right"] = is_right(q[f"{p}_pick"], q["acceptable"])
    usage = [a["_usage"] for a in answers.values()]

    # ----- pass rule on scored mild+hard -----
    n = len(mh)
    right = {p: sum(q[f"{p}_right"] for q in mh) for p in ("first", "lg", "vlm")}
    acc = {p: right[p] / n for p in right}
    passes = {p: acc[p] >= 0.90 and acc[p] >= acc["vlm"] - 0.05 for p in ("first", "lg")}
    ok = [p for p in ("first", "lg") if passes[p]]
    if len(ok) == 2:
        winner = "lg" if right["lg"] > right["first"] else "first"
    else:
        winner = ok[0] if ok else "vlm"
    label = {"first": "first choice", "lg": "LightGlue", "vlm": "VLM (Luna)"}
    outcome = (f"first choice {acc['first']:.1%} ({'passes' if passes['first'] else 'fails'}), LightGlue {acc['lg']:.1%} "
               f"({'passes' if passes['lg'] else 'fails'}), VLM {acc['vlm']:.1%}; threshold for a free option: at least 90% and at least "
               f"{acc['vlm'] - 0.05:.1%} (VLM minus 5 points). Winner: {label[winner]}" + ("" if ok else " (no free option passes, so the VLM is what is left)") + ".")
    print(outcome)

    write_outputs(qs, cal, scored, mh, names, best, cutoffs, lg_cutoff, outcome, winner, usage, n_groups, biggest, len(gal), neg_lines)


def write_outputs(qs, cal, scored, mh, names, best, cutoffs, lg_cutoff, outcome, winner, usage, n_groups, biggest, n_gal, neg_lines):
    # per_photo.csv: one row per scored query
    head = ["level", "photo", "item_id", "expected_verdict", "report_photo", "also_matches", "acceptable_ids"]
    for e in names:
        head += [f"{e}_top1", f"{e}_score", f"{e}_top5", f"{e}_top1_ok", f"{e}_top5_ok", f"{e}_right_with_cutoff"]
    head += ["best_embedder", "first_pick", "first_right", "lightglue_pick", "lightglue_count", "lightglue_right", "vlm_pick", "vlm_right"]
    with open(OUT / "per_photo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        for q in scored:
            row = [q["level"], q["photo"], q["item_id"], q["edit"], q["report_photo"], q["also_matches"], ";".join(sorted(q["acceptable"] or []))]
            for e in names:
                row += [q[e]["top"][0], f"{q[e]['scores'][0]:.4f}", ";".join(q[e]["top"]), q[e]["top1_ok"], q[e]["top5_ok"], q[e]["right"]]
            row += [best, q["first_pick"] or "none", q["first_right"], q["lg_pick"] or "none", q["lg"]["count"], q["lg_right"], q["vlm_pick"] or "none", q["vlm_right"]]
            w.writerow(row)
    # calibration.csv
    with open(OUT / "calibration.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["key", "kind", "acceptable_ids"] + [f"{e}_{c}" for e in names for c in ("top1", "score", "top1_ok")] + ["lightglue_pick", "lightglue_count", "lightglue_pick_ok"])
        for q in cal:
            w.writerow([q["key"], q["edit"], ";".join(sorted(q["acceptable"] or []))]
                       + [x for e in names for x in (q[e]["top"][0], f"{q[e]['scores'][0]:.4f}", q[e]["top1_ok"])]
                       + [q["lg"]["pick"], q["lg"]["count"], q["acceptable"] is not None and q["lg"]["pick"] in q["acceptable"]])

    s = [f"# Test 1 results ({date.today().isoformat()})", "",
         "Rules: plan.md, \"Test 1 rules (fixed before running, 2026-11-30)\". Made by `scripts/test1.py`. The new photos are AI-edited copies of "
         "the report photos, which are likely easier to match than field photos.", "",
         f"- Gallery: {n_gal} report photos from the Meridian PDF, in {n_groups} near-duplicate groups (largest {biggest}).",
         f"- Calibration: {len(cal) - len(neg_lines)} set_1 photos (aligned, mild, hard) + {len(neg_lines)} negatives (`negatives.txt`).",
         f"- Scored: {len(scored)} photos (set_2 and set_3 of aligned, mild, hard; {sum(not q['real'] for q in scored)} decoys). Dates are ignored.",
         "- \"top-1\" and \"top-5\" are over the real photos only (a decoy has no right answer); \"with cutoff\" is over all photos, decoys included, and is the share of right picks.", "",
         "## Cutoffs (set on the calibration photos)", "",
         md_table(["embedder (first choice, cosine of the top 1)", "cutoff"], [[e, cutoffs[e]] for e in names]),
         "", f"LightGlue (on {best}'s top 5, inliers after RANSAC): {lg_cutoff}", "",
         "## Step 1: embedders (scored photos)", ""]
    for title, make in (("By level", groups_of), ("By edit type, scored mild+hard", lambda r: by_edit([q for q in r if q["level"] != "aligned"])),
                        ("By edit type, all scored", by_edit)):
        s += [f"### {title}", ""]
        rows = []
        for lab, g in make(scored):
            for e in names:
                rows.append([lab, e, len(g), rate(g, f"{e}_top1", True), rate(g, f"{e}_top5", True), rate(g, f"{e}_right")])
        s += [md_table(["group", "embedder", "photos", "top-1", "top-5", "right with cutoff"], rows), ""]
    mhr = [r for r in mh if r["real"]]
    s += [f"**Best embedder: {best}** (highest top-5 on scored mild+hard real photos, "
          + ", ".join(f"{e} {sum(q[f'{e}_top5'] for q in mhr)}/{len(mhr)}" for e in names) + "; ties go to top-1).", "",
          f"## Step 2: pickers on {best}'s top 5 (right picks, decoys included)", ""]
    for title, make in (("By level", groups_of), ("By edit type, scored mild+hard", lambda r: by_edit([q for q in r if q["level"] != "aligned"])),
                        ("By edit type, all scored", by_edit)):
        s += [f"### {title}", ""]
        s += [md_table(["group", "photos", "first", "lightglue", "vlm"],
                       [[lab, len(g), rate(g, "first_right"), rate(g, "lg_right"), rate(g, "vlm_right")] for lab, g in make(scored)]), ""]
    s += ["## Pass rule (scored mild+hard)", "", outcome, "",
          "## VLM cost", "", f"{len(usage)} calls, {sum(u['tokens_in'] for u in usage)} input tokens, {sum(u['tokens_out'] for u in usage)} output tokens, "
          f"{sum(u['seconds'] for u in usage):.0f} s in all ({sum(u['seconds'] for u in usage) / len(usage):.1f} s per call).", ""]
    wrong = [q for q in scored if not (q["first_right"] or q["lg_right"] or q["vlm_right"])]
    s += [f"## Photos all three pickers get wrong ({len(wrong)})", ""] + [f"- {q['level']}/{q['photo']} ({q['edit']}, {q['report_photo']})" for q in wrong] + [""]
    (OUT / "summary.md").write_text("\n".join(s), encoding="utf-8")
    print("Wrote", OUT)


if __name__ == "__main__":
    main()
