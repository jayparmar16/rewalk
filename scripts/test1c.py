"""Test 1c: does a clearer picker prompt let a local VLM (Qwen3.5 4B, Gemma 4 12B) pick the right candidate?

Rules: plan.md, "Test 1c rules: a clearer picker prompt and local VLMs (fixed before running, 2026-12-01)".
Run from the repo root: `uv run python scripts/test1c.py [--models qwen3.5:4b,gemma4:12b-it-qat]` (needs Ollama running and the models pulled).
Step 1 (Qwen, 20 photos) always runs; step 2 (all 162 scored photos) runs only if step 1 gets at least 10 of 20 right.
The candidates are Test 1b's: MegaLoc's top 5 on the distractor gallery, read from Test 1b's embedding cache (no new embedding).
Answers are cached per model in runs/test1c_cache/<model>/vlm.json, so a re-run makes no call. Outputs: results/test1c/. Free: no API call.
"""
import csv
import json
import random
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import test1  # noqa: E402
import test1b  # noqa: E402
from rewalk import llm, match, photos  # noqa: E402

CACHE = ROOT / "runs" / "test1c_cache"
OUT = ROOT / "results" / "test1c"
MODELS = ["qwen3.5:4b", "gemma4:12b-it-qat"]
STEP1_N, STEP1_PASS = 20, 10
# The rules' prompt, word for word. {n} is unused; the candidates are numbered by the text, not by the image number.
NEW_PROMPT = """Image 1 is a new photo of a building. After it come {k} candidate photos from an older report, in order: \
the first one after image 1 is candidate 1, the next is candidate 2, and so on up to candidate {k}. \
Which candidate shows the same building element in the same place as image 1? \
The item may have changed (damage, repair) and the camera may have moved a little. \
Answer with the candidate number from 1 to {k}, not the image number, or 0 if none of them shows it."""


def slug(model):
    return model.replace(":", "-").replace("/", "-")


def step1_sample(mh_real_keys, n=STEP1_N):
    """The 20 photos of step 1: random.Random(0).sample of the sorted keys (level/set_x/file) of the 104 scored mild+hard real photos."""
    return random.Random(0).sample(sorted(mh_real_keys), n)


def is_pass(right, n=STEP1_N):
    return right >= STEP1_PASS * n // STEP1_N


def world():
    """Test 1b's setup for the distractor gallery and MegaLoc (the same code path, all cached): returns queries (scored only), tops, qimg, gimg."""
    test1.CACHE = test1b.CACHE
    negatives = test1.choose_negatives()
    mer, mer_imgs = test1b.read_pdf(test1b.MERIDIAN, "")
    dgal, dimgs = [], []
    for name in test1b.DISTRACTOR_PDFS:
        g, im = test1b.read_pdf(name, name + "/")
        dgal, dimgs = dgal + g, dimgs + im
    neg_thumbs = np.stack([test1.thumb(Image.open(p)) for p in negatives])
    keep, _ = test1b.drop_negative_twins(dgal, np.stack([test1.thumb(im) for im in dimgs]), {test1.sha256(p) for p in negatives}, neg_thumbs)
    gal, gimgs = mer + [dgal[i] for i in keep], mer_imgs + [dimgs[i] for i in keep]
    gid = [p["id"] for p in gal]
    qs = test1.build_queries(mer, np.stack([test1.thumb(im) for im in mer_imgs]), {p["id"]: {p["id"]} for p in mer}, negatives)
    for q in qs:
        q["real"] = q["acceptable"] is not None
    z = np.load(test1b.CACHE / "emb_megaloc.npz")
    assert list(z["keys"]) == gid + [q["key"] for q in qs], "Test 1b's MegaLoc cache does not match this gallery"
    sims = z["vecs"][len(gal):] @ z["vecs"][:len(gal)].T
    order = np.argsort(-sims, axis=1)[:, :match.TOP_K]
    tops = {q["key"]: [gid[j] for j in order[i]] for i, q in enumerate(qs)}
    scored = [q for q in qs if q["role"] == "scored"]
    csv_rows = {(r["level"] + "/" + r["photo"]): r for r in csv.DictReader(open(ROOT / "results" / "test1b" / "per_photo.csv", encoding="utf-8"))}
    for q in scored:  # the candidates must be exactly the ones Test 1b used; its first choice and Luna are shown beside ours
        r = csv_rows[q["key"]]
        assert r["dist_megaloc_top5"].split(";") == tops[q["key"]], q["key"]
        q["first_right"], q["luna_right"], q["luna_pick"] = r["first_right"] == "True", r["luna_right"] == "True", r["luna_pick"]
        q["qwen1b_right"] = r["qwen_right"] == "True"
    qimg = {q["key"]: photos.load_image(q["path"]) for q in scored}
    world.all_queries = qs  # with the calibration photos (set_1); Test 1e takes its worked example from there
    return scored, tops, qimg, dict(zip(gid, gimgs))


# ---------- the model calls ----------

def run_model(model, queries, tops, qimg, gimg, ask=None):
    """The model's answer for each query, cached in runs/test1c_cache/<model>/vlm.json by query + candidate ids. Asks only what is missing.
    After the 5th new answer it prints what `ollama ps` says and stops if any of the model sits on the CPU (the fit check)."""
    ask = ask or llm.ask_json
    d = CACHE / slug(model)
    d.mkdir(parents=True, exist_ok=True)
    f, meta_f = d / "vlm.json", d / "meta.json"
    cache = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    meta = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
    if cache and meta.get("prompt") != NEW_PROMPT:
        sys.exit(f"{f} was made with another prompt; remove it first.")
    key = lambda q: f"{q['key']}|{','.join(tops[q['key']])}"  # noqa: E731
    todo = [q for q in queries if key(q) not in cache]
    if todo:
        meta.update(prompt=NEW_PROMPT, options=llm.local_options())  # temperature absent = the model's default sampling
        meta_f.write_text(json.dumps(meta, indent=1), encoding="utf-8")
        print(f"{model}: {len(todo)} calls to make ({len(cache)} cached), options {llm.local_options()}", flush=True)
    with llm.local_model(model):
        for i, q in enumerate(todo, 1):
            ids = tops[q["key"]]
            a = test1b.ask_twice(ask, NEW_PROMPT.format(n=len(ids) + 1, k=len(ids)), [qimg[q["key"]]] + [gimg[g] for g in ids])
            cache[key(q)] = a
            f.write_text(json.dumps(cache), encoding="utf-8")
            print(f"  {model} {i}/{len(todo)}: {q['key']} -> {a['choice']}{' (invalid twice)' if a['invalid'] else ''} ({a['_usage']['seconds']:.1f} s)", flush=True)
            if i == 5:
                st = test1b.ollama_status() if ask is llm.ask_json else None
                meta["ollama"] = st
                meta_f.write_text(json.dumps(meta, indent=1), encoding="utf-8")
                print(f"  first 5: {sum(cache[key(x)]['_usage']['seconds'] for x in todo[:5]) / 5:.1f} s per call; ollama: {st}", flush=True)
                if st and st["size_vram_bytes"] < st["size_bytes"]:
                    sys.exit(f"{model} does not fit in GPU memory ({st}). Retry with REWALK_VLM_NUM_CTX=8192 (delete {d} first).")
    if todo and ask is llm.ask_json:
        subprocess.run(["ollama", "stop", model], capture_output=True)  # free the VRAM
    return cache


def answers_of(cache, queries, tops):
    return [cache[f"{q['key']}|{','.join(tops[q['key']])}"] for q in queries]


def score(model, queries, tops, cache):
    """Fills q[<slug>_choice/_pick/_right/_invalid/_seconds] for every query."""
    s = slug(model)
    for q, a in zip(queries, answers_of(cache, queries, tops)):
        pick = tops[q["key"]][a["choice"] - 1] if a["choice"] else None
        q[f"{s}_choice"], q[f"{s}_pick"], q[f"{s}_invalid"], q[f"{s}_seconds"] = a["choice"], pick or "none", a["invalid"], a["_usage"]["seconds"]
        q[f"{s}_right"] = test1.is_right(pick, q["acceptable"])


# ---------- reporting ----------

def counts_text(choices):
    c = Counter(choices)
    return ", ".join(f"{k}: {c[k]}" for k in range(match.TOP_K + 1))


def section(model, scored, mh, cache):
    s = slug(model)
    col = f"{s}_right"
    out = [f"### {model}", ""]
    meta = json.loads((CACHE / s / "meta.json").read_text(encoding="utf-8"))
    sec = [q[f"{s}_seconds"] for q in scored]
    calls = sum(a["calls"] for a in cache.values())
    out += [f"{calls} calls for {len(scored)} photos. Seconds per call: mean {statistics.mean(sec):.1f}, median {statistics.median(sec):.1f} "
            f"(the first call includes loading the model). Options sent: {meta['options']}. "
            f"Answers that needed a second try: {sum(a['calls'] - 1 for a in cache.values())}; photos with no valid answer twice (count as no match): {sum(q[f'{s}_invalid'] for q in scored)}."]
    st = meta.get("ollama")
    if st:
        out += [f"`ollama ps` after 5 calls: {st['size_bytes'] / 2**30:.1f} GB loaded, {st['size_vram_bytes'] / 2**30:.1f} GB of it in GPU memory (context {st['context']})."]
    out += ["", "Right picks by level:", "", test1.md_table(["group", "photos", "right"], [[lab, len(g), test1.rate(g, col)] for lab, g in test1.groups_of(scored)]), ""]
    for title, make in (("mild+hard", lambda r: test1.by_edit([q for q in r if q["level"] != "aligned"])), ("all scored", test1.by_edit)):
        out += [f"Right picks by edit type, {title}:", "", test1.md_table(["edit type", "photos", "right"], [[lab, len(g), test1.rate(g, col)] for lab, g in make(scored)]), ""]
    out += [f"Scored mild+hard: {test1.rate(mh, col)}; 95% scene bootstrap interval {test1b.ci_text(test1b.scene_units(mh, col))} (%).", "",
            f"Answers (0 = none, 1 to 5 = candidate), all scored: {counts_text([q[f'{s}_choice'] for q in scored])}. "
            f"On the 156 real photos the right candidate is the top 1 for all of them, so the right answer is 1 (or a copy of it).", ""]
    return out


def write_all(step1, queries, mh, tops, done):
    """step1: (keys, rows). done: {model: cache} for the models with all answers."""
    OUT.mkdir(parents=True, exist_ok=True)
    keys, rows = step1
    right = sum(q["qwen_step1_right"] for q in rows)
    s = ["# Test 1c results", "",
         "Rules: plan.md, \"Test 1c rules: a clearer picker prompt and local VLMs (fixed before running, 2026-12-01)\". Made by `scripts/test1c.py`. "
         "The new photos are AI-edited copies of 26 report photos, so everything rests on 26 scenes. No paid call was made.", "",
         "Prompt (the rules' text; the schema, the images and their order are Test 1b's):", "", "> " + NEW_PROMPT.replace("\n", " "), "",
         "Settings: Ollama `/api/chat`, thinking off, the schema as `format`, `num_ctx` 16384 (unless a model's section says otherwise) and the model's default "
         "sampling (no temperature sent). Test 1b's Qwen run used temperature 0, so that is a difference. An invalid answer is asked once more; a second one counts as no match.", "",
         "## Step 1: the small check (Qwen3.5 4B, 20 photos)", "",
         f"The 104 scored mild+hard real photos (set_2 and set_3 of mild and hard), keys of the form `level/set_x/file`, sorted as text; the 20 are "
         f"`random.Random(0).sample(sorted_keys, 20)`. Rule: at least {STEP1_PASS} of 20 right means the fix makes a difference.", "",
         f"**Qwen3.5 4B: {right} of {STEP1_N} right.** Answers (number: count): {counts_text([q[f'{slug(MODELS[0])}_choice'] for q in rows])}. "
         + ("The fix makes a difference, so step 2 was run." if is_pass(right) else
            "The fix does not make a difference by the rule, so the run stopped here (no step 2 or step 3), as the rules say."), "",
         "Diagnostic only, not the rule's number: reading each answer as the image number (answer minus 1) would give "
         f"{sum(test1.is_right(tops[q['key']][q[f'{slug(MODELS[0])}_choice'] - 2] if q[f'{slug(MODELS[0])}_choice'] >= 2 else None, q['acceptable']) for q in rows)} of {STEP1_N}.", "",
         test1.md_table(["photo", "answer", "pick", "right"], [[q["key"], q[f"{slug(MODELS[0])}_choice"], q[f"{slug(MODELS[0])}_pick"], q[f"{slug(MODELS[0])}_right"]] for q in rows]), ""]
    if done:
        s += ["## Step 2: all 162 scored photos", ""]
        for model, cache in done.items():
            s += section(model, queries, mh, cache)
        lab = [("first choice (Test 1b, cutoff 0.2801)", "first_right", "not re-run"), ("Luna gpt-6-luna (Test 1b, old prompt)", "luna_right", "not re-run"),
               ("Qwen3.5 4B (Test 1b, old prompt, temperature 0)", "qwen1b_right", "")] + [(f"{m} (Test 1c, new prompt)", f"{slug(m)}_right", "") for m in done]
        s += ["### Beside Test 1b", "", test1.md_table(["picker", "scored mild+hard", "95% interval (%)", "all 162 scored"],
                                                      [[name, test1.rate(mh, col), test1b.ci_text(test1b.scene_units(mh, col)), test1.rate(queries, col)] for name, col, _ in lab]), "",
              "Luna was not re-run with the new prompt (that would cost money); it answered the old prompt as meant (1 on 154 of 162).", ""]
        with open(OUT / "per_photo.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            ms = [slug(m) for m in done]
            w.writerow(["level", "photo", "item_id", "expected_verdict", "report_photo", "candidates", "first_right_1b", "luna_pick_1b", "luna_right_1b"]
                       + [f"{m}_{c}" for m in ms for c in ("choice", "pick", "right", "invalid", "seconds")])
            for q in queries:
                w.writerow([q["level"], q["photo"], q["item_id"], q["edit"], q["report_photo"], ";".join(tops[q["key"]]), q["first_right"], q["luna_pick"], q["luna_right"]]
                           + [q[f"{m}_{c}"] for m in ms for c in ("choice", "pick", "right", "invalid", "seconds")])
    s += ["## Caveats", "",
          "- Default sampling here, temperature 0 in Test 1b's Qwen run: a Qwen 1b-to-1c difference mixes the prompt and the sampling.",
          "- Luna was not re-run with the new prompt, so Luna's number is for the old prompt.",
          "- The photos are AI-edited copies of report photos, 26 scenes in all; the intervals are wide.",
          "- The candidates are shown in MegaLoc's rank order and the right one is rank 1 for every real photo, so \"always 1\" would also score well. The answer counts show whether a model does that.", ""]
    (OUT / "summary.md").write_text("\n".join(s), encoding="utf-8")
    print("Wrote", OUT)


def main():
    models = (sys.argv[sys.argv.index("--models") + 1].split(",") if "--models" in sys.argv else MODELS)
    scored, tops, qimg, gimg = world()
    mh = [q for q in scored if q["level"] != "aligned"]
    mh_real = [q for q in mh if q["real"]]
    print(f"{len(scored)} scored photos, {len(mh)} mild+hard ({len(mh_real)} real)")
    keys = step1_sample([q["key"] for q in mh_real])
    by_key = {q["key"]: q for q in scored}
    s1 = [by_key[k] for k in keys]
    first = MODELS[0]
    cache1 = run_model(first, s1, tops, qimg, gimg)
    score(first, s1, tops, cache1)
    for q in s1:
        q["qwen_step1_right"] = q[f"{slug(first)}_right"]
    right = sum(q["qwen_step1_right"] for q in s1)
    print(f"STEP 1: {first} {right} of {len(s1)} right; answers {counts_text([q[f'{slug(first)}_choice'] for q in s1])}")
    if not is_pass(right):
        write_all((keys, s1), scored, mh, tops, {})
        return
    done = {}
    for m in MODELS:
        if m in models or (CACHE / slug(m) / "vlm.json").exists():
            cache = run_model(m, scored, tops, qimg, gimg) if m in models else json.loads((CACHE / slug(m) / "vlm.json").read_text(encoding="utf-8"))
            if len(answers_of_present(cache, scored, tops)) == len(scored):
                score(m, scored, tops, cache)
                done[m] = cache
    write_all((keys, s1), scored, mh, tops, done)


def answers_of_present(cache, queries, tops):
    return [1 for q in queries if f"{q['key']}|{','.join(tops[q['key']])}" in cache]


if __name__ == "__main__":
    main()
