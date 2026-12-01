"""Test 2: how well does the whole tool work (matching, verdicts, consistency, wrong-photo check, cost and time)?

Rules: plan.md, "Test 2 rules (fixed before running, 2026-11-30)". Run from the repo root: `uv run python scripts/test2.py`.
Matching runs once per set through rewalk.pipeline.run(verdicts=False) (it is deterministic). The 3 verdict runs then call
rewalk.verdict.get_verdict with the same images and page text the pipeline would use, 8 calls at a time.
Everything slow is saved under runs/test2/ (gitignored), so a second run makes no API call and writes identical files.
A missing cached answer stops the script unless you pass --allow-api. The pipeline reads the report the old way (near_dup=False).
Outputs go to results/test2/ (names and ids only, no images).
`--model qwen3.5:4b` runs the same test on a local Ollama model instead (Test 1d, step 3): its own cache runs/test2/qwen3.5-4b/ and results
results/test2_qwen3.5-4b/, price 0, one worker, a cap of LOCAL_CAP calls, and no --allow-api (local calls are free). Resumable from its cache.
"""
import csv
import json
import os
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import test1  # noqa: E402  (the Test 1 gallery, near-duplicate groups and answer-key mapping)
from rewalk import llm, match, photos, verdict  # noqa: E402
from rewalk.pipeline import run as run_pipeline  # noqa: E402

PRICE_IN, PRICE_OUT = 0.10, 0.50   # gpt-6-luna Global, short context: dollars per 1M tokens
NEW_ASSESSMENT = 10_000            # dollars, what a new assessment costs
CAP = 950                          # hard limit on API calls, counting every retry; never raise it
LOCAL_CAP = 1200                   # for a local model (free): a sane stop, not a money limit
MAX_RETRIES = 2                    # per call, on top of the first try
WORKERS = 8
N_RUNS = 3
REPORT_ITEMS = 26
LEVELS = test1.LEVELS
CLASSES = ["same", "worse", "repaired"]
LABELS = CLASSES + ["cant_tell", "error", "none"]  # "error": the call failed; "none": no verdict was made

MATCH = ROOT / "runs" / "test2" / "match"   # one pipeline run per set, verdicts off
LUNA = ROOT / "runs" / "test2" / "luna"     # run_k/<set>/verdicts.json, wrong_photo.json, meta.json (a local model gets its own folder, see configure)
OUT = ROOT / "results" / "test2"
LOCAL = None                       # the local Ollama model tag, or None for Luna; set by configure()
# Luna's Test 2 numbers (plan.md, "Milestone 4"), shown beside a local model's
LUNA_REF = {"accuracy": "79.4%", "balanced": "79.4%", "same": "88.0%", "worse": "93.4%", "repaired": "56.7%", "consistency": "88.3%",
            "wrong": "34.6%", "seconds": "4.3"}
SETS = [(lv, n, ROOT / "data" / ("test_set" if lv == "aligned" else f"test_set_v3/{lv}") / f"set_{n}") for lv in LEVELS for n in (1, 2, 3)]


# ---------- scoring (pure functions, tested in tests/test_test2.py) ----------

def verdict_right(row):
    """A real photo with a right match and a verdict equal to the expected one. `cant_tell` and errors are wrong."""
    return bool(row["real"] and row["match_right"] and row["verdict"] == row["expected"])


def accuracy(pairs):
    """pairs: (expected, predicted)."""
    return sum(e == p for e, p in pairs) / len(pairs) if pairs else None


def balanced_accuracy(pairs):
    """Mean recall over the classes (same, worse, repaired) that occur in `pairs`."""
    recalls = [accuracy([(e, p) for e, p in pairs if e == c]) for c in CLASSES if any(e == c for e, _ in pairs)]
    return sum(recalls) / len(recalls) if recalls else None


def baseline(pairs):
    """Always answering "same", on the same photos: (accuracy, balanced accuracy)."""
    always = [(e, "same") for e, _ in pairs]
    return accuracy(always), balanced_accuracy(always)


def majority(verdicts):
    """The verdict at least 2 of the 3 runs agree on, or None (a 3-way split)."""
    top, n = Counter(verdicts).most_common(1)[0]
    return top if n >= 2 else None


def consistency(runs):
    """runs: {photo: (expected, [verdict of run 1, 2, 3])}. Returns (share where all runs agree, accuracy of the majority verdict)."""
    agree = sum(len(set(v)) == 1 for _, v in runs.values())
    right = sum(majority(v) == e for e, v in runs.values())
    return agree / len(runs), right / len(runs)


def noticed(ans):
    """The model noticed the wrong photo: same_item is no or unsure, or the verdict is cant_tell."""
    return ans["same_item"] in ("no", "unsure") or ans["verdict"] == "cant_tell"


def e2e_right(row):
    """Real photo: right match and right verdict. Decoy: no match, or same_item no or unsure."""
    if row["real"]:
        return verdict_right(row)
    return row["pick"] is None or row.get("same_item") in ("no", "unsure")


def dollars(tokens_in, tokens_out):
    return (tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1e6


def slug(model):
    return model.replace(":", "-").replace("/", "-")


def paths_for(model):
    """(cache folder, results folder) for a local model tag; (Luna's, test2's) for None."""
    if model is None:
        return ROOT / "runs" / "test2" / "luna", ROOT / "results" / "test2"
    return ROOT / "runs" / "test2" / slug(model), ROOT / "results" / f"test2_{slug(model)}"


def api_blocked(local, allow_api):
    """Missing answers stop the script unless the model is local (free) or --allow-api was given."""
    return local is None and not allow_api


def configure(model):
    """Point the module at a local model's folders, price 0, one worker and the local cap; None leaves Luna's settings alone."""
    global LUNA, OUT, LOCAL, CAP, WORKERS, PRICE_IN, PRICE_OUT
    LOCAL = model
    if model is not None:
        LUNA, OUT = paths_for(model)
        CAP, WORKERS, PRICE_IN, PRICE_OUT = LOCAL_CAP, 1, 0.0, 0.0


# ---------- the budget: every API call goes through here ----------

class CapReached(Exception):
    pass


class Budget:
    """Counts every call (retries included), refuses the CAP+1st, and saves the counts on disk after each call."""

    def __init__(self, path, ask_fn=None, model=None):
        self.path, self.ask_fn, self.lock = Path(path), ask_fn or llm.ask_json, threading.Lock()
        self.m = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        if not self.m:
            llm.load_env()
            self.m = {"date": date.today().isoformat(), "model": model or os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT", "unknown"),
                      "calls": 0, "api_retries": 0, "logical": 0, "failures": 0, "tokens_in": 0, "tokens_out": 0,
                      "match_seconds": 0.0, "call_seconds": 0.0}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.m, indent=1), encoding="utf-8")

    def add(self, **kw):
        with self.lock:
            for k, v in kw.items():
                self.m[k] += v
            self.save()

    def ask(self, prompt, images, schema):
        """llm.ask_json with up to MAX_RETRIES retries and backoff; each try counts against CAP."""
        for attempt in range(MAX_RETRIES + 1):
            with self.lock:
                if self.m["calls"] >= CAP:
                    raise CapReached(f"{CAP} calls reached")
                self.m["calls"] += 1
                self.m["api_retries"] += attempt > 0
                self.save()
            try:
                out = self.ask_fn(prompt, images, schema)
            except Exception:
                if attempt == MAX_RETRIES:
                    raise
                time.sleep(2 ** (attempt + 1))
                continue
            u = out.get("_usage") or {}
            self.add(tokens_in=u.get("tokens_in", 0), tokens_out=u.get("tokens_out", 0))
            return out


# ---------- matching: one pipeline run per set ----------

def match_sets(meta=None):
    """Run the pipeline (verdicts off) on each set that isn't saved yet. Returns {set name: (results, out dir, set dir, level)}."""
    out, start = {}, time.time()
    for lv, n, set_dir in SETS:
        name = f"{lv}_set_{n}"
        d = MATCH / name
        if not (d / "results.json").exists():
            print(f"Matching {name} ...", flush=True)
            run_pipeline(test1.PDF, set_dir, out_dir=d, verdicts=False, near_dup=False, progress=lambda m: None)  # old reader, as in Test 1
            if meta:
                meta.add(match_seconds=time.time() - start)
            start = time.time()
        out[name] = (json.loads((d / "results.json").read_text(encoding="utf-8")), d, set_dir, lv)
    return out


def match_status(res):
    """{photo name: (status, picked report photo id or None, score)} for one set's pipeline results."""
    st = {m["name"]: ("no_match", None, m["score"]) for m in res["no_match"]}
    st.update({m["name"]: ("newer_found", m["report_photo"], m["score"]) for m in res["newer_found"]})
    st.update({r["name"]: ("replaced", r["report_photo"], r["score"]) for r in res["replaced"]})
    st.update({p["name"]: ("set_aside:" + p["reason"], None, 0.0) for p in res["set_aside"]})
    return st


# ---------- verdict runs and the wrong-photo check ----------

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")


def safe_verdict(budget, old_image, new_image, text):
    """get_verdict; a call that still fails is recorded as {"error": ...}, as the pipeline does."""
    budget.add(logical=1)
    try:
        return verdict.get_verdict(budget.ask, old_image, new_image, text)
    except CapReached:
        raise
    except Exception as err:
        budget.add(failures=1)
        return {"error": f"{type(err).__name__}: {err}"}


def verdict_job(budget, res, out_dir, set_dir, r):
    old = next(p for p in res["report"]["photos"] if p["id"] == r["report_photo"])
    return safe_verdict(budget, Image.open(out_dir / old["path"]).convert("RGB"), photos.load_image(Path(set_dir) / r["name"]), old["text"])


def wrong_job(budget, old_path, new_path, text):
    return safe_verdict(budget, Image.open(old_path).convert("RGB"), photos.load_image(new_path), text)


def megaloc_vectors(gal_ids, gal_images, keys, images):
    """{key: unit vector} for the gallery and the given queries; from the Test 1 cache if it has them, else computed here."""
    f = test1.CACHE / "emb_megaloc.npz"
    have = dict(zip(*(lambda z: (list(z["keys"]), z["vecs"]))(np.load(f)))) if f.exists() else {}
    if all(k in have for k in list(gal_ids) + keys):
        return have
    print("Embedding with megaloc (no Test 1 cache) ...", flush=True)
    return dict(zip(list(gal_ids) + keys, match.EMBEDDERS["megaloc"](gal_images + images)))


def wrong_photo_picks(todo, gal, gal_images):
    """For each query dict in todo: the (report photo id, cosine) MegaLoc ranks highest outside the query's right group."""
    ids = [p["id"] for p in gal]
    vec = megaloc_vectors(ids, gal_images, [q["key"] for q in todo], [photos.load_image(q["path"]) for q in todo])
    gmat = np.stack([vec[i] for i in ids])
    picks = {}
    for q in todo:
        sims = gmat @ vec[q["key"]]
        j = next(int(j) for j in np.argsort(-sims) if ids[j] not in q["acceptable"])
        picks[q["key"]] = (ids[j], float(sims[j]))
    return picks


def run_pool(jobs, on_done):
    """jobs: list of (tag, function). Runs WORKERS at a time; on_done(tag, result) is called in this thread as each finishes."""
    start = time.time()
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(fn): tag for tag, fn in jobs}
        try:
            for i, f in enumerate(as_completed(futs), 1):
                on_done(futs[f], f.result())
                if i == 5 and len(jobs) > 5:  # time the first 5 calls and say how long the rest will take
                    eta = (time.time() - start) / 5 * (len(jobs) - 5)
                    print(f"  first 5 calls: {(time.time() - start) / 5:.1f} s each; ETA for the other {len(jobs) - 5}: {eta / 60:.0f} min", flush=True)
                if i % 50 == 0 or i == len(jobs):
                    print(f"  {i}/{len(jobs)} calls done", flush=True)
        except CapReached:
            ex.shutdown(wait=False, cancel_futures=True)
            raise


def do_calls(matches, qs, gal, gal_images, budget):
    """Make every verdict and wrong-photo call that isn't saved yet. Returns (verdicts {(run, set): {photo: verdict}}, wrong {key: dict})."""
    verdicts = {(k, name): read_json(LUNA / f"run_{k}" / name / "verdicts.json") for k in range(1, N_RUNS + 1) for name in matches}
    wrong = read_json(LUNA / "wrong_photo.json")
    jobs = []
    for (k, name), have in verdicts.items():
        res, out_dir, set_dir, _ = matches[name]
        jobs += [(("v", k, name, r["name"]), lambda args=(res, out_dir, set_dir, r): verdict_job(budget, *args))  # args=: bind now, not when run
                 for r in res["replaced"] if r["name"] not in have]
    todo = [q for q in qs if q["acceptable"] and q["photo"].split("/")[0] in ("set_2", "set_3") and q["key"] not in wrong]
    if todo:
        picks = wrong_photo_picks(todo, gal, gal_images)
        res, out_dir, _, _ = next(iter(matches.values()))
        report = {p["id"]: p for p in res["report"]["photos"]}
        for q in todo:
            wid, sim = picks[q["key"]]
            old = report[wid]
            jobs.append((("w", q["key"], wid, sim), lambda args=(out_dir / old["path"], q["path"], old["text"]): wrong_job(budget, *args)))
    if not jobs:
        return verdicts, wrong
    if api_blocked(LOCAL, test1.ALLOW_API):  # ponytail: a changed gallery or cache would otherwise spend money without asking
        sys.exit(f"{len(jobs)} cached answers are missing, so this would make API calls. Re-run with --allow-api if you mean that.")
    print(f"{len(jobs)} calls to make ({sum(j[0][0] == 'v' for j in jobs)} verdicts, {sum(j[0][0] == 'w' for j in jobs)} wrong-photo); "
          f"{budget.m['calls']} of {CAP} already used", flush=True)
    start = time.time()

    def on_done(tag, v):
        if tag[0] == "v":
            _, k, name, photo = tag
            verdicts[(k, name)][photo] = v
            write_json(LUNA / f"run_{k}" / name / "verdicts.json", verdicts[(k, name)])
        else:
            _, key, wid, sim = tag
            wrong[key] = {"wrong_report_photo": wid, "similarity": sim, "answer": v}
            write_json(LUNA / "wrong_photo.json", wrong)
    try:
        run_pool(jobs, on_done)
    finally:
        budget.add(call_seconds=time.time() - start)
    return verdicts, wrong


# ---------- rows ----------

def build_rows(matches, qs, verdicts):
    """One row per photo per run."""
    by_key = {q["key"]: q for q in qs}
    rows = []
    for k in range(1, N_RUNS + 1):
        for name, (res, _, _, lv) in matches.items():
            for photo, (status, pick, score) in sorted(match_status(res).items()):
                q = by_key[f"{lv}/{name.split('_', 1)[1]}/{photo}"]
                v = verdicts[(k, name)].get(photo) if status == "replaced" else None
                u = (v or {}).get("usage") or {}
                row = {"run": k, "level": lv, "set": name.split("_", 1)[1], "photo": photo, "item_id": q["item_id"], "expected": q["edit"],
                       "report_photo": q["report_photo"], "also_matches": q["also_matches"], "real": q["acceptable"] is not None,
                       "status": status, "pick": pick, "score": score, "match_right": test1.is_right(pick, q["acceptable"]),
                       "verdict": "none" if v is None else "error" if "error" in v else v["verdict"],
                       "same_item": (v or {}).get("same_item", ""), "reason": (v or {}).get("reason") or (v or {}).get("error", ""),
                       "tokens_in": u.get("tokens_in", ""), "tokens_out": u.get("tokens_out", ""), "seconds": u.get("seconds", "")}
                row["verdict_right"] = verdict_right(row)
                row["e2e_right"] = e2e_right(row)
                rows.append(row)
    return rows


def wrong_rows(qs, wrong):
    rows = []
    for q in qs:
        w = wrong.get(q["key"])
        if not w:
            continue
        a = w["answer"]
        err = "error" in a
        rows.append({"level": q["level"], "set": q["photo"].split("/")[0], "photo": q["photo"].split("/")[1], "item_id": q["item_id"],
                     "expected": q["edit"], "report_photo": q["report_photo"], "wrong_report_photo": w["wrong_report_photo"],
                     "similarity": round(w["similarity"], 4), "same_item": "" if err else a["same_item"], "verdict": "error" if err else a["verdict"],
                     "reason": a.get("error", a.get("reason", "")), "noticed": None if err else noticed(a),
                     "tokens_in": (a.get("usage") or {}).get("tokens_in", ""), "tokens_out": (a.get("usage") or {}).get("tokens_out", ""),
                     "seconds": (a.get("usage") or {}).get("seconds", "")})
    return rows


# ---------- reporting ----------

def p1(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def spread(xs):
    return f"{p1(mean(xs))} ({p1(min(xs))} to {p1(max(xs))})" if xs else "-"


def level_groups(rows):
    return [(lv, [r for r in rows if r["level"] == lv]) for lv in LEVELS] + [("all", rows)]


def csv_write(path, head, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows([[r[h] for h in head] for r in rows])


def summary(rows, wrows, matches, meta):
    md, pct = test1.md_table, test1.pct
    by_run = {k: [r for r in rows if r["run"] == k] for k in range(1, N_RUNS + 1)}
    scored = {k: [r for r in v if r["real"] and r["match_right"]] for k, v in by_run.items()}  # the same photos in every run
    pairs = lambda rs: [(r["expected"], r["verdict"]) for r in rs]  # noqa: E731
    s = [f"# Test 2 results ({meta['date']})", "",
         f"Rules: plan.md, \"Test 2 rules (fixed before running, 2026-11-30)\". Made by `scripts/test2.py`. Model: {meta['model']}. Matcher: MegaLoc, "
         "first choice, cutoff 0.1889 (Test 1). The new photos are AI-edited copies of the report photos, which are likely easier to match than field photos.", "",
         f"- Photos: {len(by_run[1])} in 9 sets (set_1 to set_3 of aligned, mild, hard), {sum(not r['real'] for r in by_run[1])} of them decoys. {N_RUNS} runs.",
         "- Matching is deterministic, so each set was matched once (`pipeline.run`, verdicts off) and the 3 runs share it. Each run is its own set of "
         "verdict calls, made with `verdict.get_verdict` on the same images and page text the pipeline uses.",
         "- A verdict is right when it equals `expected_verdict`; `cant_tell` and a failed call count as wrong. Verdicts are scored on real photos with a right match (all 9 sets).", ""]

    aside = [(n, p["name"], p["reason"]) for n, (res, *_) in matches.items() for p in res["set_aside"]]
    s += ["## Date check", "", f"Photos set aside by the date check: {len(aside)}" + "".join(f"\n- {n}/{p}: {why}" for n, p, why in aside)
          + f"\n\nReport date {next(iter(matches.values()))[0]['report_date']}.", ""]

    s += ["## Matching (set_2 and set_3, the Test 1 method: a right pick is the same picture as the key's, or no match for a decoy)", ""]
    m_rows = [r for r in by_run[1] if r["set"] in ("set_2", "set_3")]
    s += [md(["group", "photos", "right"], [[lab, len(g), pct(sum(r["match_right"] for r in g), len(g))] for lab, g in level_groups(m_rows)]), ""]
    s += [md(["edit type", "photos", "right"], [[e, len(g), pct(sum(r["match_right"] for r in g), len(g))]
                                                for e in CLASSES + ["decoy"] for g in [[r for r in m_rows if r["expected"] == e]]]), ""]
    losers = [r for r in by_run[1] if r["status"] == "newer_found"]
    s += [f"Photos that matched a report photo but lost to a newer photo of it (no verdict is made for them): {len(losers)}"
          + "".join(f"\n- {r['level']}/{r['set']}/{r['photo']} ({r['item_id'] or 'decoy'}, {r['expected']})" for r in losers), ""]

    s += ["## Verdicts (real photos with a right match)", "",
          "Mean over the 3 runs, with the lowest and highest run in brackets. Baseline: always answering \"same\", on the same photos.", ""]
    for title, fn, bi in (("Accuracy", accuracy, 0), ("Balanced accuracy (mean recall of same, worse, repaired)", balanced_accuracy, 1)):
        trows = []
        for lv in LEVELS + ["all"]:
            sel = {k: [r for r in v if lv in (r["level"], "all")] for k, v in scored.items()}
            accs = [fn(pairs(sel[k])) for k in sel]
            trows.append([lv, len(sel[1]), p1(baseline(pairs(sel[1]))[bi])] + [p1(a) for a in accs] + [spread(accs)])
        s += [f"### {title}", "", md(["level", "photos", "always same"] + [f"run {k}" for k in sorted(by_run)] + ["mean (range)"], trows), ""]
    s += ["### Accuracy by edit type", ""]
    trows = []
    for e in CLASSES:
        for lv in LEVELS + ["all"]:
            sel = {k: [r for r in v if r["expected"] == e and lv in (r["level"], "all")] for k, v in scored.items()}
            accs = [accuracy(pairs(sel[k])) for k in sel]
            trows.append([e, lv, len(sel[1]), p1(baseline(pairs(sel[1]))[0])] + [p1(a) for a in accs] + [spread(accs)])
    s += [md(["edit", "level", "photos", "always same"] + [f"run {k}" for k in sorted(by_run)] + ["mean (range)"], trows), ""]

    s += ["### Confusion tables (pooled over the 3 runs; rows = expected, columns = verdict)", ""]
    for lv in LEVELS:
        pooled = [r for v in scored.values() for r in v if r["level"] == lv]
        s += [f"**{lv}** ({len(pooled)} verdicts)", "",
              md(["expected"] + LABELS[:5], [[e] + [sum(r["expected"] == e and r["verdict"] == c for r in pooled) for c in LABELS[:5]] for e in CLASSES]), ""]

    s += ["## End to end (all 246 photos; real: right match and right verdict; decoy: no match, or same_item no or unsure)", ""]
    trows = []
    for lv in LEVELS + ["all"]:
        per = [[r for r in v if lv in (r["level"], "all")] for v in by_run.values()]
        accs = [sum(r["e2e_right"] for r in g) / len(g) for g in per]
        trows.append([lv, len(per[0])] + [p1(a) for a in accs] + [spread(accs)])
    s += [md(["level", "photos"] + [f"run {k}" for k in sorted(by_run)] + ["mean (range)"], trows), ""]

    s += ["## Consistency (real photos with a right match; a 3-way split is wrong for the majority)", ""]
    trows = []
    for lv in LEVELS + ["all"]:
        runs = {}
        for k, v in scored.items():
            for r in v:
                if lv in (r["level"], "all"):
                    runs.setdefault((r["level"], r["set"], r["photo"]), (r["expected"], []))[1].append(r["verdict"])
        agree, maj = consistency(runs)
        trows.append([lv, len(runs), p1(agree), p1(maj), sum(majority(v) is None for _, v in runs.values())])
    s += [md(["level", "photos", "all 3 runs agree", "majority-vote accuracy", "3-way splits"], trows), ""]
    bad = [r for r in scored[1] if all(x["verdict"] != r["expected"] for k in scored for x in scored[k] if x["photo"] == r["photo"])]
    s += [f"Real photos with a right match that are wrong in all 3 runs: {len(bad)} of {len(scored[1])}. By item and edit (count of photos):", ""]
    cnt = Counter((r["item_id"], r["expected"]) for r in bad)
    s += [f"- {i} {e}: {n}" for (i, e), n in sorted(cnt.items(), key=lambda x: (-x[1], x[0]))[:15]] + [""]

    s += ["## Wrong-photo check (156 real photos in set_2 and set_3, each given the most similar wrong report photo; one call each)", "",
          "Noticed = `same_item` is no or unsure, or the verdict is `cant_tell`. A failed call is left out.", ""]
    ok = [r for r in wrows if r["noticed"] is not None]
    s += [md(["level", "calls", "noticed", "failed calls"], [[lab, len(g), pct(sum(r["noticed"] for r in g), len(g)), len(g) - len([r for r in g if r["noticed"] is not None])]
                                                         for lab, g in level_groups(wrows)]), ""]
    s += [md(["edit type", "calls", "noticed"], [[e, len([r for r in ok if r["expected"] == e]), pct(sum(r["noticed"] for r in ok if r["expected"] == e), len([r for r in ok if r["expected"] == e]))] for e in CLASSES]), ""]
    s += [md(["same_item", "calls"], [[c, sum(r["same_item"] == c for r in wrows)] for c in verdict.SAME_ITEM]), ""]
    dec = [r for r in rows if not r["real"] and r["pick"] is not None]
    s += [f"Decoys that passed matching, per run (a decoy that is a loser has no verdict): {len(dec)} of {sum(not r['real'] for r in rows)} decoy-runs", ""]
    s += [md(["run", "level", "set", "photo", "status", "same_item", "verdict"], [[r["run"], r["level"], r["set"], r["photo"], r["status"], r["same_item"], r["verdict"]] for r in dec]), ""]
    if dec:
        s += [f"Of these, noticed (same_item no or unsure): {sum(r['same_item'] in ('no', 'unsure') for r in dec)} of {len(dec)}.", ""]

    if LOCAL:
        by_edit = lambda e: mean([accuracy(pairs([r for r in v if r["expected"] == e])) for v in scored.values()])  # noqa: E731
        runs = {}
        for v in scored.values():
            for r in v:
                runs.setdefault((r["level"], r["set"], r["photo"]), (r["expected"], []))[1].append(r["verdict"])
        agree, _ = consistency(runs)
        us = [r["seconds"] for r in rows if r["seconds"] != ""]
        mine = {"accuracy": p1(mean([accuracy(pairs(v)) for v in scored.values()])), "balanced": p1(mean([balanced_accuracy(pairs(v)) for v in scored.values()])),
                "same": p1(by_edit("same")), "worse": p1(by_edit("worse")), "repaired": p1(by_edit("repaired")), "consistency": p1(agree),
                "wrong": p1(sum(r["noticed"] for r in ok) / len(ok) if ok else None), "seconds": f"{mean(us):.1f}" if us else "-"}
        names = {"accuracy": "verdict accuracy (all levels, mean of 3 runs)", "balanced": "balanced accuracy", "same": "accuracy on same photos",
                 "worse": "accuracy on worse photos", "repaired": "accuracy on repaired photos", "consistency": "all 3 runs agree",
                 "wrong": "wrong-photo noticed", "seconds": "seconds per verdict call"}
        s += ["## Compared with Luna (Test 2, gpt-6-luna)", "", md(["measure", meta["model"], "Luna"], [[names[k], mine[k], LUNA_REF[k]] for k in names]), "",
              f"Local settings: Ollama `/api/chat`, thinking off, options {meta.get('options')}, one call at a time, the model's default sampling. "
              "Luna ran 8 calls at a time, so its seconds per call are not a like-for-like speed. "
              "Matching is deterministic and shared with Luna's run (runs/test2/match), so no matching time is counted here.", "",
              "Local runs send both images in one message. Gemma 4 on Ollama 0.40.18 sees only one image in such a message, so its numbers here are not a fair test; see plan.md, Test 1d.", ""]

    # cost and time: one verdict call per item; the recorded usage of the call that gave the answer
    u = [r for r in rows if r["tokens_in"] != ""]
    ti, to, sec = mean([r["tokens_in"] for r in u]), mean([r["tokens_out"] for r in u]), mean([r["seconds"] for r in u])
    cost = dollars(ti, to)
    wti, wto = sum(r["tokens_in"] or 0 for r in wrows), sum(r["tokens_out"] or 0 for r in wrows)
    vti, vto = sum(r["tokens_in"] for r in u), sum(r["tokens_out"] for r in u)
    price = ("Local model on this machine: $0 per call. Matching is local too. One verdict call per item, so per item = per call." if LOCAL else
             f"Prices (constants in `scripts/test2.py`): ${PRICE_IN:.2f} in and ${PRICE_OUT:.2f} out per 1M tokens ({meta['model']}, Global, short context). "
             "Matching is local and costs nothing per photo. One verdict call per item, so per item = per call.")
    ratio = ("" if LOCAL else f"A new assessment costs about ${NEW_ASSESSMENT:,}. One report of {REPORT_ITEMS} items costs ${cost * REPORT_ITEMS:.4f} in Luna calls, "
             f"which is 1 part in {NEW_ASSESSMENT / (cost * REPORT_ITEMS):,.0f} of that.")
    s += ["## Cost and time", "", price, "",
          md(["", "tokens in", "tokens out", "dollars", "seconds"],
             [[f"per verdict call ({len(u)} calls)", f"{ti:.0f}", f"{to:.0f}", f"${cost:.5f}", f"{sec:.1f}"],
              [f"per full report ({REPORT_ITEMS} items, one after another)", f"{ti * REPORT_ITEMS:.0f}", f"{to * REPORT_ITEMS:.0f}", f"${cost * REPORT_ITEMS:.4f}", f"{sec * REPORT_ITEMS:.0f}"]]), "",
          ratio, "",
          f"Whole test: {meta['calls']} calls (of the cap {CAP}), {meta['api_retries']} retries after a failed call, "
          f"{meta['calls'] - meta['api_retries'] - meta['logical']} re-asks of an invalid answer, {meta['failures']} calls that still failed. "
          f"Tokens: {meta['tokens_in']} in, {meta['tokens_out']} out = ${dollars(meta['tokens_in'], meta['tokens_out']):.4f} "
          f"(verdict runs: {vti} in, {vto} out = ${dollars(vti, vto):.4f}; wrong-photo check: {wti} in, {wto} out = ${dollars(wti, wto):.4f}).", "",
          f"Wall time: {meta['match_seconds']:.0f} s matching the 9 sets, {meta['call_seconds']:.0f} s making the calls ({WORKERS} at a time) "
          f"in the run that made them.", ""]
    return "\n".join(s)


def main(ask_fn=None):
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else None
    configure(model)
    if model:
        with llm.local_model(model):
            return run(ask_fn)
    return run(ask_fn)


def run(ask_fn=None):
    llm.MAX_RETRIES = 0  # our own counted retries replace the client's hidden ones
    budget = Budget(LUNA / "meta.json", ask_fn, LOCAL)
    if LOCAL and "options" not in budget.m:
        budget.m["options"] = llm.local_options()
        budget.save()
    gal, gal_images = test1.load_gallery()
    gal_thumbs = np.stack([test1.thumb(im) for im in gal_images])
    qs = test1.build_queries(gal, gal_thumbs, test1.near_duplicate_groups(gal, gal_thumbs), [])
    matches = match_sets(budget)
    verdicts, wrong = do_calls(matches, qs, gal, gal_images, budget)
    rows, wrows = build_rows(matches, qs, verdicts), wrong_rows(qs, wrong)
    OUT.mkdir(parents=True, exist_ok=True)
    csv_write(OUT / "per_photo.csv", ["run", "level", "set", "photo", "item_id", "expected", "report_photo", "also_matches", "status", "pick", "score",
                                      "match_right", "verdict", "same_item", "reason", "tokens_in", "tokens_out", "seconds", "verdict_right", "e2e_right"],
              [{**r, "score": f"{r['score']:.4f}"} for r in rows])
    csv_write(OUT / "wrong_photo.csv", ["level", "set", "photo", "item_id", "expected", "report_photo", "wrong_report_photo", "similarity", "same_item",
                                        "verdict", "reason", "noticed", "tokens_in", "tokens_out", "seconds"], wrows)
    (OUT / "summary.md").write_text(summary(rows, wrows, matches, budget.m), encoding="utf-8")
    print("Wrote", OUT, "| calls:", budget.m["calls"], "of", CAP)


if __name__ == "__main__":
    main()
