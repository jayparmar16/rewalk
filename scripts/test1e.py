"""Test 1e: thinking on, and one worked example, for local VLMs (Qwen3.5 4B, Gemma 4 12B), on a picker task and a verdict task.

Rules: plan.md, "Test 1e rules: thinking on and one worked example for local VLMs (fixed before running, 2026-12-01)".
Run from the repo root: `uv run python scripts/test1e.py [--fit] [--models qwen3.5:4b,gemma4:12b-it-qat]` (needs Ollama running and the models pulled).
`--fit` only does the fit check (3 picker calls per model, kept in the cache) and prints a time estimate.
Setups: T = thinking on, reason first; TE = T plus one worked example (earlier turns) before the real question.
Step 1: picker on 10 photos (the first 10 of Test 1c's 20) and verdicts on 10 real photos; step 2: each model's best passing picker setup on all 162.
Answers are cached in runs/test1e_cache/<model>/<task>/<setup>/vlm.json, so a re-run makes no call. Outputs: results/test1e/. Free: no API call.
"""
import csv
import json
import random
import statistics
import subprocess
import sys
import time
import urllib.error
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import test1  # noqa: E402
import test1b  # noqa: E402
import test1c  # noqa: E402
import test1d  # noqa: E402
import test2  # noqa: E402
from rewalk import llm, photos, verdict  # noqa: E402

TEST1_CACHE = test1.CACHE  # test1c.world() points test1.CACHE at Test 1b's cache; the verdict world needs Test 2's (the original)
CACHE = ROOT / "runs" / "test1e_cache"
OUT = ROOT / "results" / "test1e"
MODELS = ["qwen3.5:4b", "gemma4:12b-it-qat"]
SETUPS = ["T", "TE"]
N_CHECK, PICK_PASS, VERDICT_PASS = 10, 5, 7
NUM_CTX = "32768"
STEP2_MAX_HOURS = 3
FULL_TEST2_CALLS = 849  # a full local Test 2 run (9 sets x 3 runs + the wrong-photo check), for the time estimate only
LETTERS = test1d.LETTERS
slug = test1c.slug
PICK_REASON = "The new photo shows the same building element as Candidate C, in the same place, from a slightly different angle."
VERDICT_REASON = "The same building element in the same place; the damage in the old photo has been fixed in the new one."
VERDICT_LABELS = ["Image 1:", "Image 2:"]


# ---------- schemas, example choice and message layout (pure functions, tested in tests/test_test1e.py) ----------

def picker_schema(k):
    """reason first, then the letter (test1d's schema with a reason in front)."""
    return {"type": "object", "properties": {"reason": {"type": "string"}, "choice": test1d.letter_schema(k)["properties"]["choice"]},
            "required": ["reason", "choice"], "additionalProperties": False}


def verdict_schema():
    return {"type": "object", "properties": {"reason": {"type": "string"}, "same_item": {"type": "string", "enum": verdict.SAME_ITEM},
                                              "verdict": {"type": "string", "enum": verdict.VERDICT}},
            "required": ["reason", "same_item", "verdict"], "additionalProperties": False}


def picker_example(queries, tops):
    """The first set_1 mild or hard real photo (sorted by key) whose right report photo is in its Test 1b top 5, with the top 5 reordered so that
    the right candidate sits at position C (swapped with whatever is there). Returns (query, candidate ids). None if there is none."""
    for q in sorted((q for q in queries if q.get("real") and q["level"] in ("mild", "hard") and q["photo"].startswith("set_1/")), key=lambda q: q["key"]):
        ids = list(tops[q["key"]])
        right = [i for i, g in enumerate(ids) if g in q["acceptable"]]
        if right:
            ids[2], ids[right[0]] = ids[right[0]], ids[2]
            return q, ids
    return None


def picker_messages(new, cands, answer=None):
    """The picker's message list in the shape llm.ask_json's `examples` takes: label and image per message, the question last (and the answer)."""
    k = len(cands)
    msgs = [{"role": "user", "content": lab, "images": [im]} for lab, im in zip(test1d.letter_labels(k), [new] + list(cands))]
    msgs.append({"role": "user", "content": test1d.LETTER_PROMPT.format(k=k, last=LETTERS[k - 1])})
    if answer:
        msgs.append({"role": "assistant", "content": json.dumps({"reason": PICK_REASON, "choice": answer})})
    return msgs


def verdict_messages(old, new, text, answer=None):
    msgs = [{"role": "user", "content": lab, "images": [im]} for lab, im in zip(VERDICT_LABELS, [old, new])]
    msgs.append({"role": "user", "content": verdict.PROMPT.format(text=text.strip() or "(no text)")})
    if answer:
        msgs.append({"role": "assistant", "content": json.dumps({"reason": VERDICT_REASON, "same_item": "yes", "verdict": answer})})
    return msgs


def verdict_items(matches, qs):
    """One dict per replaced photo of Test 2's saved matching: key, level, set, photo, expected, real, right (match), old/new paths, page text, Luna run 1's verdict."""
    by_key = {q["key"]: q for q in qs}
    items = []
    for name, (res, out_dir, set_dir, lv) in matches.items():
        report = {p["id"]: p for p in res["report"]["photos"]}
        luna = test2.read_json(test2.LUNA / "run_1" / name / "verdicts.json")
        for r in res["replaced"]:
            key = f"{lv}/{name.split('_', 1)[1]}/{r['name']}"
            q = by_key[key]
            old = report[r["report_photo"]]
            items.append({"key": key, "level": lv, "set": name.split("_", 1)[1], "photo": r["name"], "expected": q["edit"], "real": q["acceptable"] is not None,
                          "right": test1.is_right(r["report_photo"], q["acceptable"]), "old_path": out_dir / old["path"], "new_path": Path(set_dir) / r["name"],
                          "text": old["text"], "report_photo": r["report_photo"], "luna": (luna.get(r["name"]) or {}).get("verdict", "none")})
    return items


def verdict_example(items):
    """The first set_1 real photo (sorted by set, then name, then level) whose match is right and whose expected verdict is "repaired"."""
    ok = [x for x in items if x["set"] == "set_1" and x["real"] and x["right"] and x["expected"] == "repaired"]
    return min(ok, key=lambda x: (x["set"], x["photo"], test1.LEVELS.index(x["level"])), default=None)


def verdict_sample(items, n=N_CHECK):
    """n real photos of set_2 and set_3 (all levels) with a right match: random.Random(0).sample(sorted(keys), n)."""
    by_key = {x["key"]: x for x in items if x["set"] in ("set_2", "set_3") and x["real"] and x["right"]}
    return [by_key[k] for k in random.Random(0).sample(sorted(by_key), n)]


def picker_passes(right):
    return right >= PICK_PASS


def verdict_worth(right, luna_right):
    """7 or more of 10 right, and no more than 1 behind Luna on the same 10."""
    return right >= VERDICT_PASS and right >= luna_right - 1


def best_setup(rights):
    """rights: {setup: right of 10}. The one with more right (a tie goes to T) if it passes, else None."""
    best = max(rights, key=lambda s: (rights[s], s == "T"), default=None)
    return best if best and picker_passes(rights[best]) else None


# ---------- one logical answer: up to two tries, counting every kind of failure ----------

def twice(call, valid):
    """call() -> dict with _usage (may raise ValueError, llm.ContextFull or TimeoutError); valid(answer) -> bool. An invalid try is asked once more.
    Returns {answer or None, calls, invalid, length_hits, timeouts, _usage (both tries added up)}."""
    used = {"tokens_in": 0, "tokens_out": 0, "seconds": 0.0, "thinking_chars": 0}
    hits = timeouts = 0
    for attempt in (1, 2):
        t0, a, u = time.time(), None, None
        try:
            a = call()
            u = a.get("_usage")
        except llm.ContextFull as e:  # ran out of context: an invalid answer
            hits, u = hits + 1, e.usage
        except TimeoutError:
            timeouts, u = timeouts + 1, {"seconds": round(time.time() - t0, 2)}
        except ValueError:  # JSON that does not parse
            pass
        for k in used:
            used[k] += (u or {}).get(k, 0)
        if a is not None and valid(a):
            return {"answer": {k: v for k, v in a.items() if k != "_usage"}, "calls": attempt, "invalid": False, "length_hits": hits, "timeouts": timeouts, "_usage": used}
    return {"answer": None, "calls": 2, "invalid": True, "length_hits": hits, "timeouts": timeouts, "_usage": used}


def picker_valid(a, k=5):
    return isinstance(a.get("reason"), str) and test1d.letter_to_choice(a.get("choice"), k) is not None


def verdict_valid(a):
    try:
        verdict.check(a)
        return True
    except ValueError:
        return False


def picker_job(ask, q, ids, qimg, gimg, examples):
    """The function run_cache calls for one picker photo; examples = earlier turns or None."""
    cands = [gimg[g] for g in ids]
    msgs = picker_messages(qimg, cands)
    labels = [m["content"] for m in msgs[:-1]]
    return twice(lambda: ask(msgs[-1]["content"], [qimg] + cands, picker_schema(len(ids)), labels=labels, examples=examples), lambda a: picker_valid(a, len(ids)))


def verdict_job(ask, x, examples):
    old, new = Image.open(x["old_path"]).convert("RGB"), photos.load_image(x["new_path"])
    msgs = verdict_messages(old, new, x["text"])
    return twice(lambda: ask(msgs[-1]["content"], [old, new], verdict_schema(), labels=VERDICT_LABELS, examples=examples), verdict_valid)


# ---------- the cache ----------

def think_of(model):
    """True unless Ollama refused `think: true` for this model (runs/test1e_cache/<model>/think.json; probed once with a text-only call)."""
    f = CACHE / slug(model) / "think.json"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        try:
            with llm.local_model(model, think=True):
                llm.ask_json('Reply with {"a": 1}.', [], {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"]})
            res = {"think": True}
        except urllib.error.HTTPError as e:
            res = {"think": False, "error": e.read().decode(errors="replace")[:300]}
        f.write_text(json.dumps(res), encoding="utf-8")
    return json.loads(f.read_text(encoding="utf-8"))["think"]


def run_cache(model, task, setup, items, layout, ask=None, limit=None):
    """items: [(key, fn)], fn(ask) -> record. Records are cached in runs/test1e_cache/<model>/<task>/<setup>/vlm.json; only what is missing is asked
    (at most `limit` new ones). `layout` (text) and the options must match what the cache was made with."""
    live = ask is None
    d = CACHE / slug(model) / task / setup
    d.mkdir(parents=True, exist_ok=True)
    f, meta_f = d / "vlm.json", d / "meta.json"
    cache = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    todo = [(k, fn) for k, fn in items if k not in cache][:limit]
    if not todo:
        return cache
    think = think_of(model) if live else True
    meta = {"layout": layout, "options": llm.local_options(), "think": think}
    old = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
    if cache and any(old.get(k) != v for k, v in meta.items()):
        sys.exit(f"{f} was made with other settings or messages; remove {d} first.")
    meta_f.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"{model} {task} {setup}: {len(todo)} calls to make ({len(cache)} cached), options {meta['options']}, thinking {'on' if think else 'OFF (refused)'}", flush=True)
    with llm.local_model(model, think=think):
        for i, (k, fn) in enumerate(todo, 1):
            r = fn(ask or llm.ask_json)
            cache[k] = r
            f.write_text(json.dumps(cache), encoding="utf-8")
            u = r["_usage"]
            print(f"  {model} {task} {setup} {i}/{len(todo)}: {k} -> {(r['answer'] or {}).get('choice') or (r['answer'] or {}).get('verdict')}"
                  f"{' (INVALID twice)' if r['invalid'] else ''} ({u['seconds']:.0f} s, {u['tokens_out']} tokens out, {u['thinking_chars']} chars thinking"
                  f"{', context full x%d' % r['length_hits'] if r['length_hits'] else ''})", flush=True)
    return cache


def fit_check(model, jobs, layout, ask=None):
    """3 picker T calls (kept in the cache); records `ollama ps` (runs/test1e_cache/<model>/fit.json); stops if any of the model is on the CPU."""
    f = CACHE / slug(model) / "fit.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    cache = run_cache(model, "picker", "T", jobs, layout, ask, limit=3)
    st = test1b.ollama_status() if ask is None else None
    sec = [cache[k]["_usage"]["seconds"] for k, _ in jobs[:3]]
    fit = {"ollama": st, "seconds": sec, "num_ctx": llm.local_options()["num_ctx"]}
    print(f"FIT {model}: 3 calls {sec} s; ollama ps: {st}", flush=True)
    if st and st["size_vram_bytes"] < st["size_bytes"]:
        sys.exit(f"{model} does not fit in GPU memory ({st}). Retry with REWALK_VLM_NUM_CTX=16384 (delete {CACHE / slug(model)} first).")
    f.write_text(json.dumps(fit), encoding="utf-8")
    return fit


# ---------- scoring and reporting ----------

def picker_score(rec, q, ids):
    """(choice number 0..5, picked id or None, right). An invalid answer counts as "none"."""
    a = rec["answer"]
    n = test1d.letter_to_choice(a["choice"], len(ids)) if a else 0
    pick = ids[n - 1] if n else None
    return n, pick, test1.is_right(pick, q["acceptable"])


def stats_text(recs):
    """seconds per call, tokens out per call, thinking chars per call (means), calls that hit the context limit, invalid answers (twice)."""
    n = len(recs)
    if not n:
        return ["-"] * 5
    m = lambda key: statistics.mean(r["_usage"][key] / r["calls"] for r in recs)  # noqa: E731  (per call, not per answer)
    return [f"{m('seconds'):.1f}", f"{m('tokens_out'):.0f}", f"{m('thinking_chars'):.0f}", sum(r["length_hits"] for r in recs), sum(r["invalid"] for r in recs)]


def example_text(title, msgs):
    lines = [f"{title}", "", "```"]
    for m in msgs:
        lines.append(f"{m['role']:9}| {m['content']}" + ("  [image]" if m.get("images") else ""))
    return lines + ["```", ""]


def pick_cols(model, setup):
    return f"{slug(model)}_{setup}"


def main():
    import os
    os.environ.setdefault("REWALK_VLM_NUM_CTX", NUM_CTX)
    models = sys.argv[sys.argv.index("--models") + 1].split(",") if "--models" in sys.argv else MODELS
    only_fit = "--fit" in sys.argv
    # the verdict world (Test 2's gallery, its saved matching and Luna's run 1): done first because test1c.world() changes test1.CACHE
    gal, gal_images = test1.load_gallery()
    gal_thumbs = np.stack([test1.thumb(im) for im in gal_images])
    vqs = test1.build_queries(gal, gal_thumbs, test1.near_duplicate_groups(gal, gal_thumbs), [])
    vitems = verdict_items(test2.match_sets(), vqs)
    v_sample, v_ex = verdict_sample(vitems), verdict_example(vitems)
    # the picker world (Test 1b's distractor gallery and MegaLoc top 5)
    scored, tops, qimg, gimg = test1c.world()
    mh = [q for q in scored if q["level"] != "aligned"]
    by_key = {q["key"]: q for q in scored}
    p_sample = [by_key[k] for k in test1c.step1_sample([q["key"] for q in mh if q["real"]])[:N_CHECK]]
    p_ex_q, p_ex_ids = picker_example(test1c.world.all_queries, tops)
    p_ex = picker_messages(photos.load_image(p_ex_q["path"]), [gimg[g] for g in p_ex_ids], "C")
    v_ex_msgs = verdict_messages(Image.open(v_ex["old_path"]).convert("RGB"), photos.load_image(v_ex["new_path"]), v_ex["text"], "repaired")
    ex_for = {"picker": {"T": None, "TE": p_ex}, "verdict": {"T": None, "TE": v_ex_msgs}}
    ids_of = lambda q: tops[q["key"]]  # noqa: E731
    pkey = lambda q: f"{q['key']}|{','.join(ids_of(q))}"  # noqa: E731
    layouts = {  # what the cache must match; the example ids are in it
        ("picker", "T"): "picker T", ("verdict", "T"): "verdict T",
        ("picker", "TE"): f"picker TE example {p_ex_q['key']} candidates {','.join(p_ex_ids)}", ("verdict", "TE"): f"verdict TE example {v_ex['key']}"}
    print(f"picker example {p_ex_q['key']} (candidates {p_ex_ids}); verdict example {v_ex['key']}; verdict sample {[x['key'] for x in v_sample]}", flush=True)

    def picker_items(qs, setup):
        return [(pkey(q), lambda ask, q=q, setup=setup: picker_job(ask, q, ids_of(q), qimg[q["key"]], gimg, ex_for["picker"][setup])) for q in qs]

    def verdict_items_for(setup):
        return [(x["key"], lambda ask, x=x: verdict_job(ask, x, ex_for["verdict"][setup])) for x in v_sample]

    p1, v1, step2, fits, thinks = {}, {}, {}, {}, {}
    for m in models:
        try:
            fits[m] = fit_check(m, picker_items(p_sample, "T"), layouts[("picker", "T")])
            thinks[m] = think_of(m)
            if only_fit:
                print(f"ESTIMATE {m}: {statistics.mean(fits[m]['seconds']):.0f} s per picker T call (includes loading); step 1 is 40 calls per model, "
                      f"TE and thinking-heavy photos may be slower: about {40 * statistics.mean(fits[m]['seconds']) / 60:.0f} min for this model")
                continue
            for setup in SETUPS:
                p1[m, setup] = run_cache(m, "picker", setup, picker_items(p_sample, setup), layouts["picker", setup])
            for setup in SETUPS:
                v1[m, setup] = run_cache(m, "verdict", setup, verdict_items_for(setup), layouts["verdict", setup])
            rights = {s: sum(picker_score(p1[m, s][pkey(q)], q, ids_of(q))[2] for q in p_sample) for s in SETUPS}
            b = best_setup(rights)
            print(f"STEP 1 picker {m}: right of 10 {rights}; best passing setup: {b}", flush=True)
            if b:
                per_call = statistics.mean(r["_usage"]["seconds"] for r in p1[m, b].values())  # every answer measured so far, not just the first 10
                missing = sum(pkey(q) not in p1[m, b] for q in scored)
                hours = per_call * missing / 3600
                if hours > STEP2_MAX_HOURS:
                    step2[m] = (b, None, hours)
                    print(f"STEP 2 {m} {b}: estimated {hours:.1f} h for {missing} calls at {per_call:.0f} s, over {STEP2_MAX_HOURS} h: not run", flush=True)
                else:
                    print(f"STEP 2 {m} {b}: estimated {hours:.1f} h for {missing} calls", flush=True)
                    step2[m] = (b, run_cache(m, "picker", b, picker_items(scored, b), layouts["picker", b]), hours)
        finally:
            if m in thinks:
                subprocess.run(["ollama", "stop", m], capture_output=True)  # free the VRAM
    if only_fit:
        return
    write_all(models, p_sample, v_sample, p1, v1, step2, scored, mh, tops, p_ex_q, p_ex_ids, v_ex, p_ex, v_ex_msgs, fits, thinks, pkey)


def write_all(models, p_sample, v_sample, p1, v1, step2, scored, mh, tops, p_ex_q, p_ex_ids, v_ex, p_ex, v_ex_msgs, fits, thinks, pkey):
    OUT.mkdir(parents=True, exist_ok=True)
    md = test1.md_table
    letters_of = lambda recs: Counter((r["answer"] or {}).get("choice", "invalid") for r in recs)  # noqa: E731
    s = ["# Test 1e results", "",
         "Rules: plan.md, \"Test 1e rules: thinking on and one worked example for local VLMs (fixed before running, 2026-12-01)\". Made by `scripts/test1e.py`. "
         "The new photos are AI-edited copies of 26 report photos, so everything rests on 26 scenes; 10 photos per cell is a very small check. No paid call was made.", "",
         "Setups: **T** = thinking on, the reason comes first in the answer. **TE** = T plus one worked example, sent as earlier turns before the real question. "
         "Settings: Ollama `/api/chat`, `think: true`, the schema as `format`, the model's default sampling, one image per message, an invalid answer (or one that ran "
         "out of context) is asked once more; a second one counts as no match (picker) or a failed verdict.", "",
         "## Fit check", ""]
    for m in models:
        f = fits.get(m)
        st = f and f["ollama"]
        s += [f"- {m}: 3 picker T calls took {', '.join(f'{x:.0f}' for x in f['seconds'])} s (the first includes loading); `ollama ps`: "
              + (f"{st['size_bytes'] / 2**30:.1f} GB loaded, {st['size_vram_bytes'] / 2**30:.1f} GB in GPU memory, so {'100% GPU' if st['size_vram_bytes'] >= st['size_bytes'] else 'some on the CPU'}; "
                 if st else "not recorded; ") + f"`num_ctx` {f['num_ctx']}; thinking {'accepted' if thinks[m] else 'REFUSED by Ollama, so this model ran with thinking off'}."]
    s += ["", "## The worked examples and the message layout", "",
          f"Picker example (TE): `{p_ex_q['key']}` (set_1, {p_ex_q['level']}); right report photo group {sorted(p_ex_q['acceptable'])}; its Test 1b top 5 in MegaLoc's order "
          f"{tops[p_ex_q['key']]}, with the right candidate moved to C: {p_ex_ids}.", "",
          "Past turns of every TE picker call (then the same shape for the real photo, without the assistant message). With the example sent first, one image per message:", ""]
    s += example_text("", p_ex)
    s += [f"Verdict example (TE): `{v_ex['key']}` (expected verdict repaired, match right: report photo {v_ex['report_photo']}). Past turns, then the real ones in the same shape:", ""]
    s += example_text("", v_ex_msgs)
    s += ["## Step 1: picker, 10 photos (the first 10 of Test 1c's 20 sample, in sampled order; passes at 5 of 10)", ""]
    rows = []
    for m in models:
        for setup in SETUPS:
            recs = [p1[m, setup][pkey(q)] for q in p_sample]
            right = sum(picker_score(r, q, tops[q["key"]])[2] for r, q in zip(recs, p_sample))
            c = letters_of(recs)
            rows.append([m, setup, f"{right}/10", "yes" if picker_passes(right) else "no", ", ".join(f"{k}: {c[k]}" for k in list("ABCDE") + ["none", "invalid"]), *stats_text(recs)])
    s += [md(["model", "setup", "right", "passes", "answers", "s/call", "tokens out/call", "thinking chars/call", "context full", "invalid twice"], rows), "",
          "Seconds, tokens and thinking are per call (an answer with a second try counts both calls). Tokens out are Ollama's `eval_count`, thinking included. "
          "The right candidate is MegaLoc's rank 1 for every real photo (position A in the real question), so \"always A\" scores 10 of 10; "
          "in the example it sits at C.", ""]
    s += ["## Step 1: verdicts, 10 real photos of set_2 and set_3 (right match; worth a full run at 7 of 10 and at most 1 behind Luna)", "",
          f"The 10: {', '.join(x['key'] for x in v_sample)}.", ""]
    luna = sum(x["luna"] == x["expected"] for x in v_sample)
    base = sum(x["expected"] == "same" for x in v_sample)
    rows = []
    for m in models:
        for setup in SETUPS:
            recs = [v1[m, setup][x["key"]] for x in v_sample]
            right = sum((r["answer"] or {}).get("verdict") == x["expected"] for r, x in zip(recs, v_sample))
            c = Counter((r["answer"] or {}).get("verdict", "failed") for r in recs)
            est = statistics.mean(r["_usage"]["seconds"] / r["calls"] for r in recs) * FULL_TEST2_CALLS / 3600
            rows.append([m, setup, f"{right}/10", f"{luna}/10", f"{base}/10", "yes" if verdict_worth(right, luna) else "no",
                         ", ".join(f"{k}: {c[k]}" for k in verdict.VERDICT + ["failed"]), *stats_text(recs), f"{est:.1f} h"])
    s += [md(["model", "setup", "right", "Luna run 1, same 10", "always same, same 10", "worth a full run", "verdicts", "s/call", "tokens out/call",
              "thinking chars/call", "context full", "failed twice", f"est. full Test 2 ({FULL_TEST2_CALLS} calls)"], rows), "",
          f"Expected verdicts of the 10: {dict(Counter(x['expected'] for x in v_sample))}. The full Test 2 run with thinking is not part of Test 1e; its time is estimated in the last column and the user decides.", ""]
    s += ["## Step 2: picker, all 162 scored photos, each model's best passing setup", ""]
    if not step2:
        s += ["No setup passed the picker rule for any model, so there is no step 2.", ""]
    for m, (b, cache, hours) in step2.items():
        if cache is None:
            s += [f"**{m}, setup {b}: not run.** The measured time says {hours:.1f} h for the remaining photos, more than the {STEP2_MAX_HOURS} h limit in the rules; the user decides.", ""]
            continue
        recs = [cache[pkey(q)] for q in scored]
        col = pick_cols(m, b)
        for q, r in zip(scored, recs):
            q[f"{col}_choice"], q[f"{col}_pick"], q[f"{col}_right"] = picker_score(r, q, tops[q["key"]])
        c = letters_of(recs)
        s += [f"### {m}, setup {b}", "", "Per call: seconds / tokens out / thinking chars / context full / invalid twice: " + " / ".join(map(str, stats_text(recs))) + ".", "",
              "Right picks by level:", "", md(["group", "photos", "right"], [[lab, len(g), test1.rate(g, f"{col}_right")] for lab, g in test1.groups_of(scored)]), "",
              f"Scored mild+hard: {test1.rate(mh, f'{col}_right')}; 95% scene bootstrap interval {test1b.ci_text(test1b.scene_units(mh, f'{col}_right'))} (%). "
              f"Answers: {', '.join(f'{k}: {c[k]}' for k in list('ABCDE') + ['none', 'invalid'])}.", ""]
    done = {m: v for m, v in step2.items() if v[1] is not None}
    if done:
        lab = [("first choice (Test 1b, cutoff 0.2801)", "first_right"), ("Luna gpt-6-luna (Test 1b, old prompt, not re-run)", "luna_right")] + [
            (f"{m}, {b} (Test 1e)", f"{pick_cols(m, b)}_right") for m, (b, *_) in done.items()]
        s += ["### Beside Test 1b", "", md(["picker", "scored mild+hard", "95% interval (%)", "all 162 scored"],
                                          [[name, test1.rate(mh, col), test1b.ci_text(test1b.scene_units(mh, col)), test1.rate(scored, col)] for name, col in lab]), ""]
    with open(OUT / "picker_step1.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        cols = ("letter", "choice", "right", "invalid", "seconds", "tokens_out", "thinking_chars", "context_full")
        w.writerow(["photo", "candidates"] + [f"{slug(m)}_{st}_{c}" for m in models for st in SETUPS for c in cols])
        for q in p_sample:
            row = [q["key"], ";".join(tops[q["key"]])]
            for m in models:
                for st in SETUPS:
                    r = p1[m, st][pkey(q)]
                    n, _, ok = picker_score(r, q, tops[q["key"]])
                    row += [(r["answer"] or {}).get("choice", "invalid"), n, ok, r["invalid"], r["_usage"]["seconds"], r["_usage"]["tokens_out"], r["_usage"]["thinking_chars"], r["length_hits"]]
            w.writerow(row)
    with open(OUT / "verdict_step1.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        cols = ("same_item", "verdict", "right", "failed", "seconds", "tokens_out", "thinking_chars", "context_full")
        w.writerow(["photo", "expected", "luna_run1"] + [f"{slug(m)}_{st}_{c}" for m in models for st in SETUPS for c in cols])
        for x in v_sample:
            row = [x["key"], x["expected"], x["luna"]]
            for m in models:
                for st in SETUPS:
                    r = v1[m, st][x["key"]]
                    a = r["answer"] or {}
                    row += [a.get("same_item", ""), a.get("verdict", "failed"), a.get("verdict") == x["expected"], r["invalid"], r["_usage"]["seconds"], r["_usage"]["tokens_out"],
                            r["_usage"]["thinking_chars"], r["length_hits"]]
            w.writerow(row)
    if done:
        with open(OUT / "per_photo.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["level", "photo", "item_id", "report_photo", "candidates", "first_right_1b", "luna_pick_1b", "luna_right_1b"]
                       + [f"{pick_cols(m, b)}_{c}" for m, (b, *_) in done.items() for c in ("choice", "pick", "right")])
            for q in scored:
                w.writerow([q["level"], q["photo"], q["item_id"], q["report_photo"], ";".join(tops[q["key"]]), q["first_right"], q["luna_pick"], q["luna_right"]]
                           + [q[f"{pick_cols(m, b)}_{c}"] for m, (b, *_) in done.items() for c in ("choice", "pick", "right")])
    s += ["## Caveats", "",
          "- 10 photos per cell: one photo is 10 points. These are checks, not measurements, and the pass rules are the rules' (5 of 10 for the picker, 7 of 10 and at most 1 behind Luna for verdicts).",
          "- The new photos are AI-edited copies of report photos, 26 scenes in all.",
          "- Luna's answers are run 1 of Test 2 (its prompt there had both images in one message and no `Image 1:` labels; the local models here have one image per message), so the format differs.",
          "- Default sampling for the local models, so a re-run with fresh calls could differ; the cache makes this report repeatable.", ""]
    (OUT / "summary.md").write_text("\n".join(s), encoding="utf-8")
    print("Wrote", OUT)


if __name__ == "__main__":
    main()
