"""Test 1b: a harder embedder and picker comparison (SigLIP 2, distractor photos from 8 other PDFs, a local Qwen3.5 4B picker).

Rules: plan.md, "Test 1b rules (fixed before running, 2026-11-30)". Run from the repo root: `uv run python scripts/test1b.py`.
Everything slow is cached under runs/test1b_cache/ (gitignored), so a second run reads the caches and calls nothing.
Luna is the only paid part. Without --allow-api its column stays "not run" and everything else is still computed;
with --allow-api it makes the missing calls (at most LUNA_CAP, retries included). Qwen runs locally in Ollama.
The galleries come from the new reader (near_dup=True). Reuses the scoring and answer-key code of scripts/test1.py.
Outputs go to results/test1b/ (names and ids only, no images).
"""
import collections
import csv
import json
import os
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import test1  # noqa: E402
from rewalk import llm, match, pdf, photos  # noqa: E402
from test1 import SAME_PICTURE, best_cutoff, by_edit, groups_of, is_right, jload, jsave, md_table, pick_with_cutoff, rate, sha256, thumb  # noqa: E402

CACHE = ROOT / "runs" / "test1b_cache"
OUT = ROOT / "results" / "test1b"
MERIDIAN = "meridian_2018"
DISTRACTOR_PDFS = ["barrett_2021", "gw_middle_2021", "jh_johnson_2018", "lyles_crouch_2021",
                   "mpd4d_2014", "mpd5d_2014", "one_judiciary_2014", "transportation_2021"]
ALLOW_API = "--allow-api" in sys.argv
LUNA_CAP = 200  # calls, retries included
QWEN = {"REWALK_VLM_BASE_URL": "http://localhost:11434/v1", "REWALK_VLM_MODEL": "qwen3.5:4b", "REWALK_VLM_TEMPERATURE": "0"}  # temperature 0 as in the run that is cached
DRAWS, SEED = 2000, 0
PICKERS = {"first": "first choice", "lg": "LightGlue", "luna": "Luna (gpt-6-luna)", "qwen": "Qwen3.5 4B"}
GALLERIES = {"meridian": "Meridian", "dist": "Meridian + distractors"}


# ---------- pure functions (tested in tests/test_test1b.py) ----------

def auroc(pos, neg):
    """Rank-based AUROC: the chance that a random positive scores above a random negative (ties count half). nan if either is empty."""
    if not len(pos) or not len(neg):
        return float("nan")
    _, inv, cnt = np.unique(np.concatenate([pos, neg]).astype(float), return_inverse=True, return_counts=True)
    ranks = (np.cumsum(cnt) - (cnt - 1) / 2)[inv]  # 1-based rank, the average over tied values
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def scene_units(rows, col, real_only=False):
    """One (successes, count) pair per scene: the report item for a real photo, the photo itself for a decoy."""
    units = {}
    for r in rows:
        if real_only and not r["real"]:
            continue
        u = units.setdefault(r["item_id"] if r["real"] else "decoy:" + r["key"], [0, 0])
        u[0] += bool(r[col])
        u[1] += 1
    return list(units.values())


def bootstrap_ci(units, draws=DRAWS, seed=SEED):
    """95% percentile interval of the pooled rate when whole scenes are drawn with replacement."""
    s, n = (np.array(x, dtype=float) for x in zip(*units))
    idx = np.random.default_rng(seed).integers(0, len(units), (draws, len(units)))
    tot = n[idx].sum(axis=1)
    rates = s[idx].sum(axis=1)[tot > 0] / tot[tot > 0]
    lo, hi = np.percentile(rates, [2.5, 97.5])
    return float(lo), float(hi)


def drop_negative_twins(gal, thumbs, neg_shas, neg_thumbs):
    """(kept, removed) indexes of the gallery photos. A photo is removed when it is the same picture as a negative:
    one of its hashes is a negative's hash, or the 32x24 grayscale correlation is above SAME_PICTURE."""
    corr = thumbs @ neg_thumbs.T
    removed = [i for i, p in enumerate(gal) if set(p["source_sha256s"]) & neg_shas or (corr[i] > SAME_PICTURE).any()]
    return [i for i in range(len(gal)) if i not in set(removed)], removed


def valid(a):
    return isinstance(a, dict) and isinstance(a.get("choice"), int) and 0 <= a["choice"] <= match.TOP_K


def ask_twice(ask, prompt, images):
    """An invalid or unreadable answer is asked once more; a second one counts as "no match" (choice 0, invalid True).
    Returns {choice, calls, invalid, _usage} with the usage of both tries added up."""
    used = {"tokens_in": 0, "tokens_out": 0, "seconds": 0.0}
    for attempt in (1, 2):
        try:
            a = ask(prompt, images, match.VLM_SCHEMA)
        except ValueError:  # JSON that does not parse (json.JSONDecodeError is a ValueError)
            a = None
        if isinstance(a, dict) and "_usage" in a:
            for k in used:
                used[k] += a["_usage"][k]
        if valid(a):
            return {"choice": a["choice"], "calls": attempt, "invalid": False, "_usage": used}
    return {"choice": 0, "calls": 2, "invalid": True, "_usage": used}


def pass_rule(right, n):
    """right: {first, lg, luna} counts of right picks on n photos (luna None = not run). Returns (passes, winner, text)."""
    acc = {p: right[p] / n for p in right if right[p] is not None}
    if right["luna"] is None:
        return {}, None, ("Not decided: Luna was not run. Without it: first choice " + f"{acc['first']:.1%}, LightGlue {acc['lg']:.1%} "
                          "(a free option needs at least 90% and no more than 5 points behind Luna).")
    passes = {p: acc[p] >= 0.90 and acc[p] >= acc["luna"] - 0.05 for p in ("first", "lg")}
    ok = [p for p in ("first", "lg") if passes[p]]
    winner = ("lg" if right["lg"] > right["first"] else "first") if len(ok) == 2 else ok[0] if ok else "luna"
    text = (f"first choice {acc['first']:.1%} ({'passes' if passes['first'] else 'fails'}), LightGlue {acc['lg']:.1%} "
            f"({'passes' if passes['lg'] else 'fails'}), Luna {acc['luna']:.1%}; threshold for a free option: at least 90% and at least "
            f"{acc['luna'] - 0.05:.1%} (Luna minus 5 points). Winner: {PICKERS[winner]}" + ("" if ok else " (no free option passes, so Luna is what is left)") + ".")
    return passes, winner, text


# ---------- galleries ----------

def read_pdf(name, prefix):
    """The photos the new reader finds in one report PDF (cached): a list of dicts and a list of PIL images.
    Distractor ids get the PDF name as a prefix, so they can't clash with Meridian's."""
    d = CACHE / "report" / name
    done = d / "gallery.json"
    if not done.exists():
        print(f"Reading {name} ...", flush=True)
        rep = pdf.read_report(ROOT / "data" / "reports" / name / "report.pdf", d, override_date="2000-01-01")  # ponytail: dates are ignored in Test 1b
        done.write_text(json.dumps([{k: p[k] for k in ("id", "path", "source_sha256", "source_sha256s")} for p in rep["photos"]]), encoding="utf-8")
    gal = [dict(p, id=prefix + p["id"], pdf=name) for p in json.loads(done.read_text(encoding="utf-8"))]
    return gal, [Image.open(d / p["path"]).convert("RGB") for p in gal]


# ---------- cached model work ----------

def tload():
    return jload("timing.json")


def tput(*path_and_value):
    t = tload()
    *path, value = path_and_value
    d = t
    for k in path[:-1]:
        d = d.setdefault(k, {})
    d[path[-1]] = value
    jsave("timing.json", t)


def embed_all(name, gimgs, qimgs, keys):
    """Unit vectors of the gallery photos then the query photos, cached per model. Also records the seconds (model load
    included) for each part and the peak GPU memory."""
    f = CACHE / f"emb_{name}.npz"
    if f.exists() and name in tload().get("embed", {}):
        z = np.load(f)
        if list(z["keys"]) == keys:
            return z["vecs"]
    print(f"Embedding {len(gimgs)} gallery + {len(qimgs)} query photos with {name} ...", flush=True)
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    g = match.EMBEDDERS[name](gimgs)
    t1 = time.time()
    q = match.EMBEDDERS[name](qimgs)
    t2 = time.time()
    peak = torch.cuda.max_memory_allocated() / 2**20
    match.free()
    vecs = np.concatenate([g, q])
    np.savez(f, keys=np.array(keys), vecs=vecs)
    tput("embed", name, {"gallery_s": round(t1 - t0, 1), "n_gallery": len(gimgs), "query_s": round(t2 - t1, 1), "n_query": len(qimgs), "peak_mb": round(peak)})
    return vecs


def lightglue_timed(wanted, qimg, gimg):
    before = len(jload("lightglue.json"))
    torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    counts = test1.lightglue_counts(wanted, qimg, gimg)
    if len(counts) > before:
        tput("lightglue", {"seconds": round(time.time() - t0, 1), "pairs": len(counts) - before, "per_photo": match.TOP_K,
                           "peak_mb": round(torch.cuda.max_memory_allocated() / 2**20)})
        match.free()
    return counts


@contextmanager
def vlm_env(local):
    """The VLM that llm.ask_json talks to: the local Qwen (Ollama) if `local`, else Azure (Luna)."""
    keys = list(QWEN)
    old = {k: os.environ.get(k) for k in keys}
    for k in keys:
        os.environ.pop(k, None)
    if local:
        os.environ.update(QWEN)
    try:
        yield
    finally:
        for k, v in old.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def vlm_picks(name, queries, tops, qimg, gimg, allow, ask=None, cap=None):
    """The VLM's answer for each scored query, cached by query + candidate ids in vlm_<name>.json.
    Returns (cache, number of answers still missing). With allow=False nothing is called."""
    ask = ask or llm.ask_json
    cache = jload(f"vlm_{name}.json")
    key = lambda q: f"{q['key']}|{','.join(tops[q['key']])}"  # noqa: E731
    todo = [q for q in queries if key(q) not in cache]
    if not todo or not allow:
        return cache, len(todo)
    calls = sum(a["calls"] for a in cache.values())

    def counted(*args):
        nonlocal calls
        if cap is not None and calls >= cap:
            sys.exit(f"Stopped: {calls} {name} calls made, the cap is {cap}. The cache keeps what was done.")
        calls += 1
        return ask(*args)
    for i, q in enumerate(todo, 1):
        ids = tops[q["key"]]
        a = ask_twice(counted, test1.VLM_PROMPT_OLD.format(n=len(ids) + 1, k=len(ids)), [qimg[q["key"]]] + [gimg[g] for g in ids])
        cache[key(q)] = a
        jsave(f"vlm_{name}.json", cache)
        print(f"  {name} {i}/{len(todo)}: {q['key']} -> {a['choice']}{' (invalid twice)' if a['invalid'] else ''} ({a['_usage']['seconds']:.1f} s)", flush=True)
        if i == 5:
            print(f"  first 5 {name} photos: {sum(cache[key(x)]['_usage']['seconds'] for x in todo[:5]) / 5:.1f} s per photo", flush=True)
    return cache, 0


def ollama_status():
    """What `ollama ps` reports for the loaded model (call while it is loaded)."""
    with urllib.request.urlopen("http://localhost:11434/api/ps", timeout=10) as r:
        m = json.load(r)["models"]
    return {"size_bytes": m[0]["size"], "size_vram_bytes": m[0]["size_vram"], "context": m[0].get("context_length")} if m else None


# ---------- scoring the embedders ----------

def score_embedder(qs, cal, sims, gid, tag):
    """Fills q[tag] (top 5, scores, pick, right, top1_ok, top5_ok) for every query; returns the cutoff set on the calibration photos."""
    order = np.argsort(-sims, axis=1)[:, :match.TOP_K]
    index = {q["key"]: i for i, q in enumerate(qs)}
    for i, q in enumerate(qs):
        q[tag] = {"top": [gid[j] for j in order[i]], "scores": [float(sims[i, j]) for j in order[i]]}
    cutoff = best_cutoff([(q[tag]["scores"][0], q[tag]["top"][0], q["acceptable"]) for q in cal])
    for q in qs:
        r = q[tag]
        r["pick"] = pick_with_cutoff(r["top"][0], r["scores"][0], cutoff)
        r["right"] = is_right(r["pick"], q["acceptable"])
        r["top1_ok"] = q["real"] and r["top"][0] in q["acceptable"]
        r["top5_ok"] = q["real"] and bool(set(r["top"]) & q["acceptable"])
        for c in ("top1_ok", "top5_ok", "right"):
            q[f"{tag}_{c}"] = r[c]
    return cutoff


def auroc_of(rows, tag):
    """Positives: real photos whose top 1 is right. Negatives: decoys and negatives. Score: the top-1 cosine."""
    pos = [q[tag]["scores"][0] for q in rows if q["real"] and q[tag]["top1_ok"]]
    neg = [q[tag]["scores"][0] for q in rows if not q["real"]]
    return auroc(np.array(pos), np.array(neg))


def ci_text(units):
    lo, hi = bootstrap_ci(units)
    return f"{100 * lo:.1f} to {100 * hi:.1f}"


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    test1.CACHE = CACHE  # ponytail: test1's cache helpers (jload, jsave, lightglue_counts) read this global
    negatives = test1.choose_negatives()
    neg_lines = [p.relative_to(ROOT).as_posix() for p in negatives]
    assert neg_lines == (ROOT / "results" / "test1" / "negatives.txt").read_text(encoding="utf-8").split(), "the negatives differ from Test 1's"

    # ----- galleries -----
    mer, mer_imgs = read_pdf(MERIDIAN, "")
    dgal, dimgs, per_pdf = [], [], {}
    for name in DISTRACTOR_PDFS:
        g, im = read_pdf(name, name + "/")
        dgal, dimgs, per_pdf[name] = dgal + g, dimgs + im, len(g)
    neg_shas = {sha256(p) for p in negatives}
    neg_thumbs = np.stack([thumb(Image.open(p)) for p in negatives])
    keep, removed = drop_negative_twins(dgal, np.stack([thumb(im) for im in dimgs]), neg_shas, neg_thumbs)
    gal = mer + [dgal[i] for i in keep]
    gimgs = mer_imgs + [dimgs[i] for i in keep]
    gid = [p["id"] for p in gal]
    n_mer = len(mer)
    print(f"Meridian: {n_mer} photos. Distractors: {len(dgal)} read, {len(removed)} removed (a negative's twin), {len(keep)} kept. Gallery: {len(gal)}")

    mer_thumbs = np.stack([thumb(im) for im in mer_imgs])
    qs = test1.build_queries(mer, mer_thumbs, {p["id"]: {p["id"]} for p in mer}, negatives)
    qimg = {q["key"]: photos.load_image(q["path"]) for q in qs}
    gimg = dict(zip(gid, gimgs))
    for q in qs:
        q["real"] = q["acceptable"] is not None
    scored = [q for q in qs if q["role"] == "scored"]
    cal = [q for q in qs if q["role"] == "cal"]
    mh = [q for q in scored if q["level"] != "aligned"]
    print(f"{len(cal)} calibration photos, {len(scored)} scored photos ({len(mh)} mild+hard)")

    # ----- step 1: embedders, both galleries -----
    names = list(match.EMBEDDERS)
    keys = gid + [q["key"] for q in qs]
    cutoffs = {}
    for name in names:
        vecs = embed_all(name, gimgs, [qimg[q["key"]] for q in qs], keys)
        sims = vecs[len(gal):] @ vecs[:len(gal)].T
        cutoffs[name] = {"meridian": score_embedder(qs, cal, sims[:, :n_mer], gid[:n_mer], f"meridian_{name}"),
                         "dist": score_embedder(qs, cal, sims, gid, f"dist_{name}")}
    mhr = [q for q in mh if q["real"]]
    best = max(names, key=lambda n: (sum(q[f"dist_{n}_top5_ok"] for q in mhr), sum(q[f"dist_{n}_top1_ok"] for q in mhr), auroc_of(qs, f"dist_{n}")))
    print("Best embedder (distractor gallery):", best)

    # ----- step 2: pickers on the best embedder's top 5, distractor gallery -----
    tag = f"dist_{best}"
    tops = {q["key"]: q[tag]["top"] for q in qs}
    counts = lightglue_timed([(q["key"], g) for q in cal + scored for g in tops[q["key"]]], qimg, gimg)
    for q in cal + scored:
        c = [counts[f"{q['key']}|{g}"] for g in tops[q["key"]]]
        b = int(np.argmax(c))
        q["lg"] = {"pick": tops[q["key"]][b], "count": c[b]}
    lg_cutoff = best_cutoff([(q["lg"]["count"], q["lg"]["pick"], q["acceptable"]) for q in cal])
    match.free()

    for q in scored:
        q["first_pick"] = q[tag]["pick"]
        q["lg_pick"] = pick_with_cutoff(q["lg"]["pick"], q["lg"]["count"], lg_cutoff)

    with vlm_env(local=False):
        luna, luna_missing = vlm_picks("luna", scored, tops, qimg, gimg, ALLOW_API, cap=LUNA_CAP)
    if luna_missing:
        print(f"LUNA NOT RUN: {luna_missing} calls are missing from the cache (add --allow-api to make them).")
    had = len(jload("vlm_qwen.json"))
    with vlm_env(local=True):
        qwen, _ = vlm_picks("qwen", scored, tops, qimg, gimg, True)
        if len(qwen) > had:  # Qwen ran just now: note what Ollama says, then free the VRAM
            tput("ollama", ollama_status())
            subprocess.run(["ollama", "stop", QWEN["REWALK_VLM_MODEL"]], capture_output=True)

    for q in scored:
        for p, cache in (("luna", luna), ("qwen", qwen)):
            a = cache.get(f"{q['key']}|{','.join(tops[q['key']])}")
            q[f"{p}_pick"] = ("none" if not a["choice"] else tops[q["key"]][a["choice"] - 1]) if a else "not run"
            q[f"{p}_invalid"] = bool(a and a["invalid"])
            q[f"{p}_right"] = None if not a else is_right(None if not a["choice"] else tops[q["key"]][a["choice"] - 1], q["acceptable"])
        a = qwen.get(f"{q['key']}|{','.join(tops[q['key']])}")
        # diagnostic only, not the rule's number: Qwen mostly answers the image number (candidate k is image k+1), so also score "answer - 1"
        q["qwen_diag_right"] = is_right(tops[q["key"]][a["choice"] - 2] if a["choice"] >= 2 else None, q["acceptable"])
        q["first_right"] = is_right(q["first_pick"], q["acceptable"])
        q["lg_right"] = is_right(q["lg_pick"], q["acceptable"])

    n = len(mh)
    right = {p: (None if mh[0][f"{p}_right"] is None else sum(q[f"{p}_right"] for q in mh)) for p in ("first", "lg", "luna")}
    passes, winner, outcome = pass_rule(right, n)
    print(outcome)
    write_outputs(locals())


def write_outputs(L):
    qs, cal, scored, mh, names, best = L["qs"], L["cal"], L["scored"], L["mh"], L["names"], L["best"]
    cutoffs, lg_cutoff, gal, n_mer, outcome = L["cutoffs"], L["lg_cutoff"], L["gal"], L["n_mer"], L["outcome"]
    luna, qwen, luna_missing = L["luna"], L["qwen"], L["luna_missing"]
    tags = [f"{g}_{e}" for g in GALLERIES for e in names]
    pickers = ["first", "lg", "luna", "qwen"]

    # per_photo.csv
    head = ["level", "photo", "item_id", "expected_verdict", "report_photo", "also_matches", "acceptable_ids"]
    for t in tags:
        head += [f"{t}_{c}" for c in ("top1", "score", "top5", "top1_ok", "top5_ok", "right_with_cutoff")]
    head += ["best_embedder", "first_pick", "first_right", "lightglue_pick", "lightglue_count", "lightglue_right",
             "luna_pick", "luna_right", "qwen_pick", "qwen_right", "qwen_invalid"]
    with open(OUT / "per_photo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        for q in scored:
            row = [q["level"], q["photo"], q["item_id"], q["edit"], q["report_photo"], q["also_matches"], ";".join(sorted(q["acceptable"] or []))]
            for t in tags:
                r = q[t]
                row += [r["top"][0], f"{r['scores'][0]:.4f}", ";".join(r["top"]), r["top1_ok"], r["top5_ok"], r["right"]]
            row += [best, q["first_pick"] or "none", q["first_right"], q["lg_pick"] or "none", q["lg"]["count"], q["lg_right"],
                    q["luna_pick"], "not run" if q["luna_right"] is None else q["luna_right"], q["qwen_pick"], q["qwen_right"], q["qwen_invalid"]]
            w.writerow(row)
    # calibration.csv
    with open(OUT / "calibration.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["key", "kind", "acceptable_ids"] + [f"{t}_{c}" for t in tags for c in ("top1", "score", "top1_ok")] + ["lightglue_pick", "lightglue_count", "lightglue_pick_ok"])
        for q in cal:
            w.writerow([q["key"], q["edit"], ";".join(sorted(q["acceptable"] or []))]
                       + [x for t in tags for x in (q[t]["top"][0], f"{q[t]['scores'][0]:.4f}", q[t]["top1_ok"])]
                       + [q["lg"]["pick"], q["lg"]["count"], q["real"] and q["lg"]["pick"] in q["acceptable"]])
    # distractors.txt
    d = ["Distractor galleries for Test 1b (the new reader, near_dup=True).", ""]
    for name, k in L["per_pdf"].items():
        gone = [L["dgal"][i]["id"] for i in L["removed"] if L["dgal"][i]["pdf"] == name]
        d.append(f"{name}: {k} photos read, {len(gone)} removed (the same picture as a negative), {k - len(gone)} kept" + (": " + ", ".join(gone) if gone else ""))
    d += ["", f"Total: {len(L['dgal'])} read, {len(L['removed'])} removed, {len(L['keep'])} kept. Meridian: {n_mer}. Gallery with distractors: {len(gal)}.",
          "The 20 negatives:"] + ["  " + x for x in L["neg_lines"]]
    (OUT / "distractors.txt").write_text("\n".join(d) + "\n", encoding="utf-8")

    # summary.md
    tm = tload()
    allq = qs
    s = ["# Test 1b results", "",
         "Rules: plan.md, \"Test 1b rules (fixed before running, 2026-11-30)\". Made by `scripts/test1b.py`. The new photos are AI-edited copies of "
         "the report photos, which are likely easier to match than field photos. Test 1 (`results/test1`) is unchanged.", "",
         f"- Galleries: **Meridian** = {n_mer} report photos (new reader). **Meridian + distractors** = {len(gal)} photos "
         f"({len(L['keep'])} distractors from 8 other PDFs; {len(L['removed'])} more were removed because they are the same picture as one of the 20 negatives; `distractors.txt`). The distractor gallery decides.",
         f"- Calibration: {len(cal) - len(L['neg_lines'])} set_1 photos + {len(L['neg_lines'])} negatives. Scored: {len(scored)} photos "
         f"(set_2 and set_3 of aligned, mild, hard; {sum(not q['real'] for q in scored)} decoys; {len(mh)} are mild+hard). Dates are ignored.",
         "- \"top-1\" and \"top-5\" are over the real photos only; \"with cutoff\" is over all photos, decoys included. A distractor is always a wrong answer.",
         "- Intervals are 95% bootstrap intervals over scenes (the 26 report items; each decoy is its own unit), "
         f"{DRAWS} draws, seed {SEED}. They are wide: the 156 real photos are 26 scenes.", "",
         "## Cutoffs (set on the calibration photos; cosine of the top 1)", "",
         md_table(["embedder", "Meridian", "Meridian + distractors"], [[e, f"{cutoffs[e]['meridian']:.4f}", f"{cutoffs[e]['dist']:.4f}"] for e in names]),
         "", f"LightGlue (on {best}'s top 5 in the distractor gallery, inliers after RANSAC): {lg_cutoff}", "",
         "## Step 1: embedders (scored photos)", ""]
    for g, gname in GALLERIES.items():
        for title, make in (("by level", groups_of), ("by edit type, mild+hard", lambda r: by_edit([q for q in r if q["level"] != "aligned"]))):
            s += [f"### {gname}, {title}", ""]
            rows = [[lab, e, len(gr), rate(gr, f"{g}_{e}_top1_ok", True), rate(gr, f"{g}_{e}_top5_ok", True), rate(gr, f"{g}_{e}_right")]
                    for lab, gr in make(scored) for e in names]
            s += [md_table(["group", "embedder", "photos", "top-1", "top-5", "right with cutoff"], rows), ""]
        s += [f"### {gname}, scored mild+hard, 95% intervals (%)", "",
              md_table(["embedder", "top-1", "top-5"], [[e, ci_text(scene_units(mh, f"{g}_{e}_top1_ok", True)), ci_text(scene_units(mh, f"{g}_{e}_top5_ok", True))] for e in names]), ""]
    s += ["### No-match AUROC (top-1 cosine; positives are real photos whose top 1 is right, negatives are decoys and the 20 negatives)", "",
          "\"All 266\" includes the calibration photos, which also set the cutoffs; the other two columns split them.", "",
          md_table(["embedder", "gallery", "all 266", "scored only (162)", "calibration only (104)"],
                   [[e, gname, f"{auroc_of(qs, f'{g}_{e}'):.3f}", f"{auroc_of(scored, f'{g}_{e}'):.3f}", f"{auroc_of(cal, f'{g}_{e}'):.3f}"]
                    for e in names for g, gname in GALLERIES.items()]), ""]
    mhn = len(mhr := [q for q in mh if q["real"]])
    s += [f"**Best embedder: {best}** (highest top-5 on scored mild+hard real photos in the distractor gallery: "
          + ", ".join(f"{e} {sum(q[f'dist_{e}_top5_ok'] for q in mhr)}/{mhn}" for e in names) + "; ties go to top-1, then AUROC).", "",
          f"## Step 2: pickers on {best}'s top 5, distractor gallery (right picks, decoys included)", ""]
    lab = lambda p: PICKERS[p] + (" (not run)" if p == "luna" and luna_missing else "")  # noqa: E731
    for title, make in (("by level", groups_of), ("by edit type, mild+hard", lambda r: by_edit([q for q in r if q["level"] != "aligned"])),
                        ("by edit type, all scored", by_edit)):
        s += [f"### {title}", ""]
        s += [md_table(["group", "photos"] + [lab(p) for p in pickers],
                       [[lb, len(gr)] + ["not run" if p == "luna" and luna_missing else rate(gr, f"{p}_right") for p in pickers] for lb, gr in make(scored)]), ""]
    s += ["### Scored mild+hard, 95% intervals (%)", "",
          md_table(["picker", "right", "interval"], [[lab(p), "not run" if p == "luna" and luna_missing else rate(mh, f"{p}_right"),
                                                   "-" if p == "luna" and luna_missing else ci_text(scene_units(mh, f"{p}_right"))] for p in pickers]), "",
          "## Pass rule (scored mild+hard, distractor gallery)", "", outcome, "",
          "Qwen3.5 4B is reported beside the others; it does not change the rule.", ""]
    dist = collections.Counter(a["choice"] for a in qwen.values())
    s += ["Qwen's answers (number: count): " + ", ".join(f"{k}: {dist[k]}" for k in sorted(dist)) + ". It almost never says 1: the prompt calls the "
          "candidates 1 to 5 but shows them as images 2 to 6, and Qwen mostly answers the image number. The rule says the prompt stays as it is, so the number above stands.",
          f"Diagnostic, not the rule's number: reading Qwen's answer as the image number (answer minus 1) gives {rate(mh, 'qwen_diag_right')} on scored mild+hard "
          f"(95% interval {ci_text(scene_units(mh, 'qwen_diag_right'))}).", ""]
    inv = sum(q["qwen_invalid"] for q in scored)
    ret = sum(a["calls"] - 1 for a in qwen.values())
    s += [f"Qwen: {ret} answers needed a second try; {inv} photos got no valid answer twice and count as \"no match\".", ""]

    s += ["## Time and memory", ""]
    emb = tm.get("embed", {})
    rows = [[e, f"{emb[e]['gallery_s']:.0f} s for {emb[e]['n_gallery']} photos", f"{emb[e]['query_s'] / emb[e]['n_query']:.2f}", f"{emb[e]['peak_mb']}"] for e in names if e in emb]
    s += [md_table(["embedder", "gallery (model load included)", "s per query photo (load included)", "peak GPU MB"], rows), ""]
    lgt = tm.get("lightglue")
    if lgt:
        s += [f"LightGlue (DISK): {lgt['seconds']} s for {lgt['pairs']} pairs ({lgt['seconds'] / (lgt['pairs'] / lgt['per_photo']):.2f} s per query photo, model load included), peak GPU {lgt['peak_mb']} MB.", ""]
    for p, cache in (("Luna", luna), ("Qwen3.5 4B", qwen)):
        if not cache:
            s += [f"{p}: not run.", ""]
            continue
        u = [a["_usage"] for a in cache.values()]
        calls = sum(a["calls"] for a in cache.values())
        s += [f"{p}: {calls} calls, {sum(x['tokens_in'] for x in u)} input tokens, {sum(x['tokens_out'] for x in u)} output tokens, "
              f"{sum(x['seconds'] for x in u):.0f} s in all ({sum(x['seconds'] for x in u) / calls:.1f} s per call).", ""]
    ol = tm.get("ollama")
    if ol:
        s += [f"Ollama reports the Qwen3.5 4B model at {ol['size_bytes'] / 2**30:.1f} GB, of which {ol['size_vram_bytes'] / 2**30:.1f} GB in GPU memory (context {ol['context']}, set by this test).", ""]
    s += ["Qwen runs through Ollama's native /api/chat with thinking off, the schema as `format`, a context of 16384 tokens and temperature 0 "
          "(the model's default context of 262144 does not fit the GPU and runs partly on the CPU).", ""]

    ran = [p for p in pickers if not (p == "luna" and luna_missing)]
    wrong = [q for q in scored if not any(q[f"{p}_right"] for p in ran)]
    s += [f"## Photos that every picker that ran gets wrong ({len(wrong)})", ""] + [f"- {q['level']}/{q['photo']} ({q['edit']}, {q['report_photo']})" for q in wrong] + [""]
    s += ["## Caveats", "",
          "- The test photos are AI-edited copies of 26 report photos, so the 156 real scored photos are 26 scenes. Use the intervals, not the point numbers alone.",
          "- Calibration and scored photos come from the same 26 scenes (and the cutoffs, set on set_1, are scored on set_2 and set_3 of the same scenes).",
          "- The seconds include model load. Qwen's answers use temperature 0; Luna's use the model's default settings.",
          "- A pick is also right when it is the other copy of the right picture; the gallery merges copies, so this matters less than in Test 1.", ""]
    (OUT / "summary.md").write_text("\n".join(s), encoding="utf-8")
    print("Wrote", OUT)


if __name__ == "__main__":
    main()
