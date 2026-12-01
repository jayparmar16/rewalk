"""Test 1d: lettered candidates ("Candidate A:" before each image, answer a letter) for local VLMs (Qwen3.5 4B, Gemma 4 12B).

Rules: plan.md, "Test 1d rules: lettered candidates, Gemma 4 and local verdicts (fixed before running, 2026-12-01)".
Run from the repo root: `uv run python scripts/test1d.py [--models qwen3.5:4b,gemma4:12b-it-qat]` (needs Ollama running and the models pulled).
Step 1 (20 photos, Test 1c's sample): Qwen with letters; Gemma with letters and with Test 1c's number prompt. A prompt passes at 10 of 20 or more.
Step 2 (all 162 scored photos): each model with its best step-1 prompt (more right; a tie goes to letters), only if that prompt passed.
Step 3 (local verdicts) is `uv run python scripts/test2.py --model <tag>`.
The candidates are Test 1b's (MegaLoc's top 5 on the distractor gallery, from its embedding cache). Answers are cached in
runs/test1d_cache/<model>/<prompt>/, so a re-run makes no call; Test 1c's cached Qwen answers (number prompt) are reused. Outputs: results/test1d/. Free: no API call.
"""
import csv
import json
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import test1  # noqa: E402
import test1b  # noqa: E402
import test1c  # noqa: E402
from rewalk import llm, match  # noqa: E402

CACHE = ROOT / "runs" / "test1d_cache"
OUT = ROOT / "results" / "test1d"
MODELS = ["qwen3.5:4b", "gemma4:12b-it-qat"]
PASS_AT = 10  # of 20
LETTERS = "ABCDE"
# The rules' prompt, word for word ({k} candidates, {last} the last letter). The labels and the schema are below.
LETTER_PROMPT = """Above are a new photo of a building and {k} candidate photos from an older report, labelled Candidate A to Candidate {last}. \
Which candidate shows the same building element in the same place as the new photo? \
The item may have changed (damage, repair) and the camera may have moved a little. \
Answer with the candidate's letter, or "none" if none of them shows it."""
PROMPTS = {"letters": "letters (Candidate A to E)", "numbers": "numbers (Test 1c prompt)"}
slug = test1c.slug


# ---------- the letter prompt (pure functions, tested in tests/test_test1d.py) ----------

def letter_schema(k):
    return {"type": "object", "properties": {"choice": {"type": "string", "enum": list(LETTERS[:k]) + ["none"]}},
            "required": ["choice"], "additionalProperties": False}


def letter_labels(k):
    return ["New photo:"] + [f"Candidate {c}:" for c in LETTERS[:k]]


def letter_to_choice(letter, k):
    """A -> 1 (MegaLoc's top 1), B -> 2, ...; "none" -> 0; anything else -> None (invalid)."""
    if letter == "none":
        return 0
    return LETTERS.index(letter) + 1 if isinstance(letter, str) and len(letter) == 1 and letter in LETTERS[:k] else None


def letter_ask(ask, k):
    """Wrap `ask` into a function with the (prompt, images, schema) shape of test1b.ask_twice; it sends the labels and the letter schema,
    and turns the letter into the candidate number (None = invalid, which ask_twice asks again)."""
    def asker(prompt, images, schema):
        a = ask(prompt, images, letter_schema(k), labels=letter_labels(k))
        return {**a, "choice": letter_to_choice(a.get("choice"), k)}
    return asker


def ask_for(prompt_name, ask, k):
    """(prompt text, ask function for test1b.ask_twice) of one prompt."""
    if prompt_name == "letters":
        return LETTER_PROMPT.format(k=k, last=LETTERS[k - 1]), letter_ask(ask, k)
    return test1c.NEW_PROMPT.format(n=k + 1, k=k), ask  # Test 1c's number prompt: images only, no labels


def best_prompt(rights):
    """rights: {prompt: right count out of 20}. The one with more right; a tie goes to letters. None if it did not pass."""
    best = max(rights, key=lambda p: (rights[p], p == "letters"), default=None)
    return best if best and rights[best] >= PASS_AT else None


def counts_text(choices, prompt):
    c = Counter(choices)
    if prompt == "letters":
        return ", ".join([f"none: {c[0]}"] + [f"{LETTERS[i - 1]}: {c[i]}" for i in range(1, match.TOP_K + 1)])
    return test1c.counts_text(choices)


# ---------- the model calls ----------

def key_of(q, tops):
    return f"{q['key']}|{','.join(tops[q['key']])}"


def seeded(model, prompt_name):
    """Test 1c's cached answers for this model (number prompt only), same photo and candidates."""
    d = test1c.CACHE / slug(model)
    if prompt_name == "numbers" and (d / "vlm.json").exists() and (d / "meta.json").exists():
        if json.loads((d / "meta.json").read_text(encoding="utf-8")).get("prompt") == test1c.NEW_PROMPT:
            return json.loads((d / "vlm.json").read_text(encoding="utf-8"))
    return {}


def run_model(model, prompt_name, queries, tops, qimg, gimg, ask=None, calls=True):
    """The model's answer for each query with this prompt, cached in runs/test1d_cache/<model>/<prompt>/vlm.json. Asks only what is missing
    (nothing if calls=False). After the 5th new answer it prints the seconds per call and what `ollama ps` says, and stops if any of
    the model sits on the CPU (the fit check)."""
    live = ask is None
    ask = ask or llm.ask_json
    d = CACHE / slug(model) / prompt_name
    d.mkdir(parents=True, exist_ok=True)
    f, meta_f = d / "vlm.json", d / "meta.json"
    cache = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    meta = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
    text = ask_for(prompt_name, ask, match.TOP_K)[0]
    if cache and meta.get("prompt") != text:
        sys.exit(f"{f} was made with another prompt; remove it first.")
    for k, v in seeded(model, prompt_name).items():
        cache.setdefault(k, v)
    todo = [q for q in queries if key_of(q, tops) not in cache]
    if not todo or not calls:
        return cache
    meta.update(prompt=text, options=llm.local_options())  # temperature absent = the model's default sampling
    meta_f.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"{model} {prompt_name}: {len(todo)} calls to make ({len(cache)} cached), options {llm.local_options()}", flush=True)
    with llm.local_model(model):
        for i, q in enumerate(todo, 1):
            ids = tops[q["key"]]
            prompt, asker = ask_for(prompt_name, ask, len(ids))
            a = test1b.ask_twice(asker, prompt, [qimg[q["key"]]] + [gimg[g] for g in ids])
            cache[key_of(q, tops)] = a
            f.write_text(json.dumps(cache), encoding="utf-8")
            print(f"  {model} {prompt_name} {i}/{len(todo)}: {q['key']} -> {a['choice']}{' (invalid twice)' if a['invalid'] else ''} ({a['_usage']['seconds']:.1f} s)", flush=True)
            if i == 5:
                st = test1b.ollama_status() if live else None
                meta["ollama"] = st
                meta_f.write_text(json.dumps(meta, indent=1), encoding="utf-8")
                print(f"  first 5: {sum(cache[key_of(x, tops)]['_usage']['seconds'] for x in todo[:5]) / 5:.1f} s per call; ollama: {st}", flush=True)
                if st and st["size_vram_bytes"] < st["size_bytes"]:
                    sys.exit(f"{model} does not fit in GPU memory ({st}). Retry with REWALK_VLM_NUM_CTX=8192 (delete {d} first).")
    if live:
        subprocess.run(["ollama", "stop", model], capture_output=True)  # free the VRAM
    return cache


def score(tag, queries, tops, cache):
    """Fills q[<tag>_choice/_pick/_right/_invalid/_seconds] for every query that has an answer."""
    for q in queries:
        a = cache.get(key_of(q, tops))
        if a is None:
            continue
        pick = tops[q["key"]][a["choice"] - 1] if a["choice"] else None
        q[f"{tag}_choice"], q[f"{tag}_pick"], q[f"{tag}_invalid"], q[f"{tag}_seconds"] = a["choice"], pick or "none", a["invalid"], a["_usage"]["seconds"]
        q[f"{tag}_right"] = test1.is_right(pick, q["acceptable"])


# ---------- reporting ----------

def section(model, prompt, scored, mh, tops, cache):
    tag = f"{slug(model)}_{prompt}"
    col = f"{tag}_right"
    out = [f"### {model}, {PROMPTS[prompt]}", ""]
    meta = json.loads((CACHE / slug(model) / prompt / "meta.json").read_text(encoding="utf-8"))
    ans = [cache[key_of(q, tops)] for q in scored]
    sec = [a["_usage"]["seconds"] for a in ans]
    out += [f"{sum(a['calls'] for a in ans)} calls for {len(scored)} photos. Seconds per call: mean {statistics.mean(sec):.1f}, median {statistics.median(sec):.1f} "
            f"(the first call includes loading the model). Options sent: {meta['options']}. "
            f"Answers that needed a second try: {sum(a['calls'] - 1 for a in ans)}; photos with no valid answer twice (count as no match): {sum(a['invalid'] for a in ans)}."]
    st = meta.get("ollama")
    if st:
        out += [f"`ollama ps` after 5 calls: {st['size_bytes'] / 2**30:.1f} GB loaded, {st['size_vram_bytes'] / 2**30:.1f} GB of it in GPU memory (context {st['context']})."]
    out += ["", "Right picks by level:", "", test1.md_table(["group", "photos", "right"], [[lab, len(g), test1.rate(g, col)] for lab, g in test1.groups_of(scored)]), ""]
    for title, make in (("mild+hard", lambda r: test1.by_edit([q for q in r if q["level"] != "aligned"])), ("all scored", test1.by_edit)):
        out += [f"Right picks by edit type, {title}:", "", test1.md_table(["edit type", "photos", "right"], [[lab, len(g), test1.rate(g, col)] for lab, g in make(scored)]), ""]
    out += [f"Scored mild+hard: {test1.rate(mh, col)}; 95% scene bootstrap interval {test1b.ci_text(test1b.scene_units(mh, col))} (%).", "",
            f"Answers, all scored: {counts_text([q[f'{tag}_choice'] for q in scored], prompt)}. "
            f"On the 156 real photos the right candidate is the top 1 for all of them, so the right answer is 1 / A (or a copy of it).", ""]
    return out


def write_all(step1, scored, mh, tops, step2):
    """step1: [(model, prompt, right, choices)]; step2: {(model, prompt): cache} for the pairs run on all 162 photos."""
    OUT.mkdir(parents=True, exist_ok=True)
    s = ["# Test 1d results", "",
         "Rules: plan.md, \"Test 1d rules: lettered candidates, Gemma 4 and local verdicts (fixed before running, 2026-12-01)\". Made by `scripts/test1d.py`. "
         "The new photos are AI-edited copies of 26 report photos, so everything rests on 26 scenes. No paid call was made.", "",
         "Letter prompt (the rules' text; before each image goes a text label, `New photo:` then `Candidate A:` to `Candidate E:`, in MegaLoc's rank order; "
         "the question comes last; the answer is a letter or \"none\"):", "", "> " + LETTER_PROMPT.replace("\n", " "), "",
         "Settings: Ollama `/api/chat`, thinking off, the schema as `format`, `num_ctx` 16384 unless a section says otherwise, the model's default sampling, "
         "one message per label and image, the question as the last message. An invalid answer is asked once more; a second one counts as no match.", "",
         "## Step 1: the 20-photo check", "",
         f"The same 20 photos as Test 1c (`random.Random(0).sample` of the sorted keys of the 104 scored mild+hard real photos). A prompt passes at {PASS_AT} or more of 20 right. "
         "Qwen with the number prompt is Test 1c's cached run (not repeated).", "",
         test1.md_table(["model", "prompt", "right of 20", "passes", "answers"],
                        [[m, PROMPTS[p], f"{r}/20", "yes" if r >= PASS_AT else "no", counts_text(c, p)] for m, p, r, c in step1]), ""]
    models = list(dict.fromkeys(m for m, *_ in step1))
    s += ["Best prompt per model (more right; a tie goes to letters; it must pass): " + "; ".join(
        f"{m}: {PROMPTS[b] if (b := best_prompt({p: r for mm, p, r, _ in step1 if mm == m})) else 'none passed, so no step 2'}" for m in models), ""]
    if step2:
        s += ["## Step 2: all 162 scored photos", ""]
        for (m, p), cache in step2.items():
            s += section(m, p, scored, mh, tops, cache)
        lab = [("first choice (Test 1b, cutoff 0.2801)", "first_right"), ("Luna gpt-6-luna (Test 1b, old prompt, not re-run)", "luna_right"),
               ("Qwen3.5 4B (Test 1b, old prompt, temperature 0)", "qwen1b_right")] + [(f"{m}, {p}", f"{slug(m)}_{p}_right") for m, p in step2]
        s += ["### Beside Test 1b", "", test1.md_table(["picker", "scored mild+hard", "95% interval (%)", "all 162 scored"],
                                                      [[name, test1.rate(mh, col), test1b.ci_text(test1b.scene_units(mh, col)), test1.rate(scored, col)] for name, col in lab]), "",
              "Luna was not re-run (that would cost money) and has the old prompt (numbers, no labels); the local models have the letter or number prompt of their section, "
              "so the formats differ and Luna is not directly comparable.", ""]
    pairs = list(dict.fromkeys([(m, p) for m, p, *_ in step1] + list(step2)))
    pairs = [(m, p) for m, p in pairs if any(f"{slug(m)}_{p}_right" in q for q in scored)]
    with open(OUT / "per_photo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        cols = ("choice", "pick", "right", "invalid", "seconds")
        w.writerow(["level", "photo", "item_id", "expected_verdict", "report_photo", "candidates", "first_right_1b", "luna_pick_1b", "luna_right_1b"]
                   + [f"{slug(m)}_{p}_{c}" for m, p in pairs for c in cols])
        for q in scored:
            w.writerow([q["level"], q["photo"], q["item_id"], q["edit"], q["report_photo"], ";".join(tops[q["key"]]), q["first_right"], q["luna_pick"], q["luna_right"]]
                       + [q.get(f"{slug(m)}_{p}_{c}", "") for m, p in pairs for c in cols])
    s += ["## Caveats", "",
          "- Default sampling for the local models; Luna's calls also used its defaults, but Test 1b's Qwen run used temperature 0.",
          "- Luna was not re-run, and had the number prompt; letters and numbers differ in format, so Luna is not directly comparable.",
          "- The new photos are AI-edited copies of report photos, 26 scenes in all, so the intervals are wide.",
          "- Found while checking Test 2: Gemma 4 on Ollama 0.40.18 sees only one image of a message that holds several (3 colour images sent in one message gave 1 seen; one image per message gave 3). "
          "The number prompt sends all 6 images in one message, so Gemma's number result is handicapped; the letter prompt sends one image per message and is not.",
          "- The right candidate is MegaLoc's rank 1 for every real photo and the candidates are shown in rank order, so \"always A\" or \"always 1\" would also score well. The answer counts show whether a model does that.", ""]
    (OUT / "summary.md").write_text("\n".join(s), encoding="utf-8")
    print("Wrote", OUT)


def main():
    models = sys.argv[sys.argv.index("--models") + 1].split(",") if "--models" in sys.argv else MODELS
    scored, tops, qimg, gimg = test1c.world()
    mh = [q for q in scored if q["level"] != "aligned"]
    mh_real = [q for q in mh if q["real"]]
    print(f"{len(scored)} scored photos, {len(mh)} mild+hard ({len(mh_real)} real)")
    by_key = {q["key"]: q for q in scored}
    s1 = [by_key[k] for k in test1c.step1_sample([q["key"] for q in mh_real])]
    step1 = []  # (model, prompt, right of 20, choices)
    plan = [(models[0], "letters", True), (models[0], "numbers", False)] + [(m, p, True) for m in models[1:] for p in ("letters", "numbers")]
    for m, p, calls in plan:
        cache = run_model(m, p, s1, tops, qimg, gimg, calls=calls)
        if any(key_of(q, tops) not in cache for q in s1):
            continue  # not run (Qwen's number prompt has only Test 1c's cache)
        score(f"{slug(m)}_{p}", s1, tops, cache)
        right = sum(q[f"{slug(m)}_{p}_right"] for q in s1)
        step1.append((m, p, right, [q[f"{slug(m)}_{p}_choice"] for q in s1]))
        print(f"STEP 1: {m} {p}: {right} of {len(s1)} right; answers {counts_text(step1[-1][3], p)}", flush=True)
    step2 = {}
    for m in models:
        b = best_prompt({p: r for mm, p, r, _ in step1 if mm == m})
        if b:
            cache = run_model(m, b, scored, tops, qimg, gimg)
            score(f"{slug(m)}_{b}", scored, tops, cache)
            step2[(m, b)] = cache
    write_all(step1, scored, mh, tops, step2)


if __name__ == "__main__":
    main()
