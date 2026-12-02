"""Test 3: verdicts on the Dallas set. Rules: plan.md, "Test 3 rules: verdicts on the Dallas set".

Run from the repo root: PYTHONUTF8=1 uv run python scripts/test3.py [luna_high luna_default qwen]   (all three by default)
Answers are cached in runs/test3_cache/<model>/run_<n>.json, so a re-run makes no calls. Outputs: results/test3/.
"""
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rewalk import llm, verdict  # noqa: E402

DATA = ROOT / "data" / "test_set_dallas"
CACHE = ROOT / "runs" / "test3_cache"
OUT = ROOT / "results" / "test3"
CATS = ["minor", "moderate", "severe", "repaired"]
EXPECT = {"minor": "worse", "moderate": "worse", "severe": "worse", "repaired": "repaired"}
MODELS = {"luna_high": 3, "luna_default": 1, "qwen": 1, "qwen_nothink": 1}  # model -> runs; qwen_nothink is an extra check (thinking off), added after the rules
PRICE = (0.10, 0.50)  # gpt-6-luna, $ per 1M tokens in, out
CAP = 1.00  # $ of Luna spend at which the harness stops

SYSTEM = ("You compare two photos of the same spot at a property, taken years apart, for a building condition report. "
          "Photo 1 (OLD) is from the earlier report and may be lower quality (smaller, blurrier or faded). Photo 2 (NEW) is from a recent visit.")
PROMPT = """Item in the report: {system}
Deficiency noted in the old report: {deficiency}
Recommendation in the old report: {recommendation}

1. Is it the same item? Judge by the things around and behind it that don't change between visits. The camera may have moved, so some things can be out of frame.

2. Look deeply and closely at the item in both photos for any damage, including minor damage. Small changes count: one new defect is enough for "worse". Use the deficiency the report describes to know what was already wrong.
   - worse: Photo 2 shows damage or wear that Photo 1 does not.
   - repaired: damage you can see in Photo 1 (or named in the report) is gone in Photo 2, or the item was replaced, refinished or repainted.
   - same: the condition has not changed.
   - cant_tell: not the same item, or the item can't be seen.

Differences in sharpness, light, colour or angle are not changes to the item. But don't dismiss clear damage in Photo 2 as the old photo just being too blurry to show it."""
LABELS = ["Photo 1 (old):", "Photo 2 (new):"]
SCHEMA = {"type": "object", "properties": {"reason": {"type": "string"}, "same_item": {"type": "string", "enum": verdict.SAME_ITEM},
                                           "verdict": {"type": "string", "enum": verdict.VERDICT}},
          "required": ["reason", "same_item", "verdict"], "additionalProperties": False}


def read_csv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pairs(data=DATA, context_csv=ROOT / "data" / "report_context_dallas.csv"):
    """The 100 pairs in answer-key order: {key, id, category, expected, old, new, prompt}."""
    ctx = {r["id"]: r for r in read_csv(context_csv)}
    out = []
    for r in read_csv(data / "answer_key.csv"):
        if r["category"] not in CATS:
            continue
        c = ctx[r["report_photo"]]
        out.append({"key": f"{r['report_photo']}|{r['category']}", "id": r["report_photo"], "category": r["category"],
                    "expected": EXPECT[r["category"]], "old": ROOT / r["source"], "new": data / r["photo"],
                    "prompt": PROMPT.format(system=c["system"], deficiency=c["deficiency"], recommendation=c["recommendation"])})
    return sorted(out, key=lambda p: (p["id"], CATS.index(p["category"])))


def valid(a):
    return isinstance(a, dict) and a.get("verdict") in verdict.VERDICT and a.get("same_item") in verdict.SAME_ITEM and isinstance(a.get("reason"), str)


def dollars(u):
    return (u.get("tokens_in", 0) * PRICE[0] + u.get("tokens_out", 0) * PRICE[1]) / 1e6


def ask_twice(ask, p):
    """One retry for an invalid answer; a second invalid answer is scored wrong (verdict None)."""
    used = {"tokens_in": 0, "tokens_out": 0, "seconds": 0.0, "reasoning_tokens": 0, "thinking_chars": 0}
    for attempt in (1, 2):
        try:
            a = ask(p)
        except (ValueError, llm.ContextFull) as e:
            a = {"_usage": getattr(e, "usage", None) or {}}
        for k in used:
            used[k] += (a.get("_usage") or {}).get(k, 0)
        if valid(a):
            return {"verdict": a["verdict"], "same_item": a["same_item"], "reason": a["reason"], "calls": attempt, "usage": used}
    return {"verdict": None, "same_item": None, "reason": "", "calls": 2, "usage": used}


def real_ask(p):
    old, new = Image.open(p["old"]).convert("RGB"), Image.open(p["new"]).convert("RGB")
    return llm.ask_json(p["prompt"], [old, new], SCHEMA, labels=LABELS, system=SYSTEM)


def setting(model):
    """Environment for one model setting; returns the keys it set so they can be put back."""
    env = {"luna_high": {"REWALK_VLM_REASONING": "high"}, "luna_default": {},
           "qwen": {"REWALK_VLM_BASE_URL": "http://localhost:11434", "REWALK_VLM_MODEL": "qwen3.5:4b", "REWALK_VLM_THINK": "1",
                    "REWALK_VLM_NUM_CTX": "32768"},
           "qwen_nothink": {"REWALK_VLM_BASE_URL": "http://localhost:11434", "REWALK_VLM_MODEL": "qwen3.5:4b", "REWALK_VLM_NUM_CTX": "32768"}}[model]
    return env


def run_model(model, n_runs, todo, ask=real_ask, cache=CACHE, spent=None):
    """Answers for every run, from the cache or by asking. spent: a one-item list with Luna's running $ total (checked against CAP)."""
    keys = ("REWALK_VLM_REASONING", "REWALK_VLM_BASE_URL", "REWALK_VLM_MODEL", "REWALK_VLM_THINK", "REWALK_VLM_NUM_CTX")
    saved = {k: os.environ.pop(k, None) for k in keys}
    os.environ.update(setting(model))
    try:
        runs = []
        for n in range(1, n_runs + 1):
            path = cache / model / f"run_{n}.json"
            done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            for p in todo:
                if p["key"] in done:
                    continue
                if spent is not None and model.startswith("luna") and spent[0] >= CAP:
                    raise SystemExit(f"stopped: Luna spend ${spent[0]:.2f} reached the ${CAP:.2f} cap")
                done[p["key"]] = rec = ask_twice(ask, p)
                if spent is not None and model.startswith("luna"):
                    spent[0] += dollars(rec["usage"])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(done, indent=1), encoding="utf-8")
                print(f"{model} run {n} {p['key']}: {rec['verdict']} ({rec['usage']['seconds']:.0f} s)", flush=True)
            runs.append(done)
        return runs
    finally:
        for k in keys:
            os.environ.pop(k, None)
            if saved[k] is not None:
                os.environ[k] = saved[k]


def score(todo, runs):
    """Per run: right per category and overall, answer shares per category; plus 3-run agreement."""
    per_run = []
    for done in runs:
        right = {c: sum(done[p["key"]]["verdict"] == p["expected"] for p in todo if p["category"] == c) for c in CATS}
        answers = {c: Counter(str(done[p["key"]]["verdict"]) for p in todo if p["category"] == c) for c in CATS}
        same_item = sum(done[p["key"]]["same_item"] == "yes" for p in todo)
        per_run.append({"right": right, "total": sum(right.values()), "answers": answers, "same_item_yes": same_item})
    agree = sum(len({d[p["key"]]["verdict"] for d in runs}) == 1 for p in todo) if len(runs) > 1 else None
    return per_run, agree


def usage_line(runs):
    recs = [r for d in runs for r in d.values()]
    n = len(recs) or 1
    tot = {k: sum(r["usage"].get(k, 0) for r in recs) for k in ("tokens_in", "tokens_out", "reasoning_tokens", "seconds", "thinking_chars")}
    return (f"{len(recs)} answers, {tot['tokens_in'] / n:.0f} tokens in and {tot['tokens_out'] / n:.0f} out per answer"
            f" ({tot['reasoning_tokens'] / n:.0f} reasoning), {tot['seconds'] / n:.1f} s per answer", tot)


def write(todo, results):
    OUT.mkdir(parents=True, exist_ok=True)
    s = ["# Test 3: verdicts on the Dallas set", "",
         "Rules: plan.md, \"Test 3 rules: verdicts on the Dallas set\". 25 Dallas report photos x minor, moderate, severe and repaired = 100 pairs; "
         "expected worse, worse, worse, repaired. \"same\" is not scored. The prompt gives the report's system heading, deficiency and recommendation. "
         "The new photos are AI edits of the report photos.", "",
         "Baselines: always \"worse\" 75 of 100; always \"repaired\" 25 of 100.", "",
         "| model | run | minor | moderate | severe | repaired | all 100 | same_item yes |", "|---|---|---|---|---|---|---|---|"]
    for model, (per_run, agree, _) in results.items():
        for n, r in enumerate(per_run, 1):
            s.append(f"| {model} | {n} | " + " | ".join(f"{r['right'][c]}/25" for c in CATS) + f" | **{r['total']}/100** | {r['same_item_yes']} |")
        if len(per_run) > 1:
            m = {c: sum(r["right"][c] for r in per_run) / len(per_run) for c in CATS}
            s.append(f"| {model} | mean | " + " | ".join(f"{m[c]:.1f}" for c in CATS) + f" | **{sum(m.values()):.1f}** | |")
    s += ["", "## Answers per category (all runs pooled)", "", "| model | category | worse | repaired | same | cant_tell | invalid |", "|---|---|---|---|---|---|---|"]
    for model, (per_run, agree, runs) in results.items():
        for c in CATS:
            tot = Counter()
            for r in per_run:
                tot += r["answers"][c]
            s.append(f"| {model} | {c} | " + " | ".join(str(tot[v]) for v in ("worse", "repaired", "same", "cant_tell", "None")) + " |")
    s += ["", "## Consistency, cost and time", ""]
    for model, (per_run, agree, runs) in results.items():
        line, tot = usage_line(runs)
        cost = f", ${sum(dollars(r['usage']) for d in runs for r in d.values()):.3f} in all" if model.startswith("luna") else ", free (local)"
        s.append(f"- **{model}:** {line}{cost}" + (f"; the same answer in all {len(runs)} runs on {agree} of 100 pairs" if agree is not None else "") + ".")
    s += ["", "## Misses (every run)", "", "| model | run | pair | expected | answer | reason |", "|---|---|---|---|---|---|"]
    for model, (per_run, agree, runs) in results.items():
        for n, d in enumerate(runs, 1):
            for p in todo:
                a = d[p["key"]]
                if a["verdict"] != p["expected"]:
                    s.append(f"| {model} | {n} | {p['key']} | {p['expected']} | {a['verdict']} | {a['reason'].replace('|', '/').replace(chr(10), ' ')[:220]} |")
    s += ["", "Caveats: AI-edited photos of 25 report photos, one photo each; the minor edits were checked by eye as visible; Luna's price is $0.10 in and $0.50 out per 1M tokens."]
    (OUT / "summary.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    with open(OUT / "per_pair.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        cols = [(m, n) for m, (_, _, runs) in results.items() for n in range(1, len(runs) + 1)]
        w.writerow(["pair", "id", "category", "expected"] + [f"{m}_run{n}" for m, n in cols])
        for p in todo:
            w.writerow([p["key"], p["id"], p["category"], p["expected"]] + [results[m][2][n - 1][p["key"]]["verdict"] for m, n in cols])


def main(models):
    todo = pairs()
    assert len(todo) == 100, len(todo)
    spent = [0.0]
    results = {}
    for model in models:
        runs = run_model(model, MODELS[model], todo, spent=spent)
        per_run, agree = score(todo, runs)
        results[model] = (per_run, agree, runs)
        print(model, [r["total"] for r in per_run], flush=True)
    write(todo, results)
    print("wrote", OUT / "summary.md")


if __name__ == "__main__":
    main(sys.argv[1:] or list(MODELS))
