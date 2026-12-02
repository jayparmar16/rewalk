"""Test 5: selective prediction — how much of a PCA report can be automated safely?

Rules: plan.md, "Test 5 rules: selective prediction — how much can be automated safely? (fixed before running, 2026-12-01)".
Run from the repo root:
  PYTHONUTF8=1 uv run python scripts/test5.py                 # free: score whatever is cached + Meridian Test 2 cross-check
  PYTHONUTF8=1 uv run python scripts/test5.py --go            # PAID (Luna): runs 2..5 on all 125 Dallas pairs (reuses Test 3b run 1; cap $0.60)
  PYTHONUTF8=1 uv run python scripts/test5.py --qwen          # FREE (local Ollama qwen3.5:4b, thinking off): runs 1..5 on all 125 Dallas pairs
  PYTHONUTF8=1 uv run python scripts/test5.py --go --qwen     # both

Caches: runs/test5_cache/<model>/run_<n>.json (Luna run 1 is read-only from runs/test3_cache/luna_high_v2/run_1.json).
Outputs: results/test5/ (summary.md, per_pair.csv, risk_coverage.csv, figures/).
"""
import argparse
import csv
import json
import math
import os
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import matplotlib
import numpy as np
import openai

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test3  # noqa: E402
import test3b  # noqa: E402
from rewalk import llm, verdict  # noqa: E402

ROOT = test3.ROOT
CACHE = ROOT / "runs" / "test5_cache"
LUNA_RUN1 = test3.CACHE / "luna_high_v2" / "run_1.json"
MERIDIAN_CSV = ROOT / "results" / "test2" / "per_photo.csv"
OUT = ROOT / "results" / "test5"
FIG = OUT / "figures"

K = 5
CAP = 0.60  # $ cap on new Luna spend in runs/test5_cache/luna/
WORKERS = 8
ALL_CATS = ["same"] + test3.CATS
VALID = set(verdict.VERDICT)
DRAWS = np.random.default_rng(0).integers(0, 25, (2000, 25))  # 2000 scene resamplings of the 25 Dallas photos, seed 0

INK, MUTED, SURFACE = "#0b0b0b", "#52514e", "#fcfcfb"
C_LUNA, C_QWEN, C_ORACLE, C_BAD, C_GOOD = "#2a78d6", "#eb6834", "#52514e", "#b3261e", "#0d7a3e"


# --- pure scoring & selective-prediction functions (tested in tests/test_test5.py) ---

def vote_entropy(answers):
    """Shannon entropy (bits) of the k answers; each invalid verdict counts as its own distinct outcome."""
    k = len(answers)
    if k == 0:
        return 0.0
    labels = [a.get("verdict") if a.get("verdict") in VALID else f"__inv_{i}" for i, a in enumerate(answers)]
    counts = Counter(labels).values()
    return -sum((c / k) * math.log2(c / k) for c in counts if c)


def summarize_votes(answers, expected):
    """Aggregate k runs for one pair into majority verdict, vote agreement, entropy, and app-rule eligibility."""
    k = len(answers)
    valid_votes = [a["verdict"] for a in answers if a.get("verdict") in VALID]
    counts = Counter(valid_votes)
    ent = vote_entropy(answers)
    if not counts:
        maj, top_n, tied, same_ok = None, 0, True, False
    else:
        top = counts.most_common(2)
        top_v, top_n = top[0]
        tied = len(top) > 1 and top[1][1] == top_n
        maj = None if tied else top_v
        same_ok = (not tied) and all(a.get("same_item") == "yes" for a in answers if a.get("verdict") == maj)
    agreement = top_n / k if k else 0.0
    right = (maj is not None) and (maj == expected)
    flag_same_pass = (not tied) and (maj in ("worse", "repaired")) and same_ok
    rank_key = (1 if not tied else 0, round(agreement, 6), round(-ent, 6))
    return {
        "k": k, "verdicts": [a.get("verdict") for a in answers], "majority": maj, "top_count": top_n,
        "agreement": agreement, "entropy": ent, "tied": tied, "same_item_ok": same_ok,
        "right": right, "flag_same_pass": flag_same_pass, "rank_key": rank_key,
    }


def risk_coverage_curve(rows):
    """Exact risk-coverage curve over rows with `rank_key` and `right`.
    Ties at the same rank_key are averaged analytically (expected risk over all random tie orders).
    Returns {points: [(cov, risk), ...], aurc: float, oracle_aurc: float, base_risk: float, steps: [...]}.
    """
    n = len(rows)
    if n == 0:
        return {"points": [], "aurc": 0.0, "oracle_aurc": 0.0, "base_risk": 0.0, "steps": []}
    groups = {}
    for r in rows:
        groups.setdefault(r["rank_key"], []).append(r)
    ordered = [groups[k] for k in sorted(groups, reverse=True)]
    m_prev = 0
    err_prev = 0.0
    risks = []
    steps = []
    for g in ordered:
        g_size = len(g)
        g_err = sum(not r["right"] for r in g)
        for j in range(1, g_size + 1):
            m = m_prev + j
            risks.append((err_prev + j * (g_err / g_size)) / m)
        m_prev += g_size
        err_prev += g_err
        steps.append({"key": g[0]["rank_key"], "n": m_prev, "coverage": m_prev / n, "risk": err_prev / m_prev,
                      "precision": 1.0 - err_prev / m_prev, "errors": int(err_prev)})
    aurc = sum(risks) / n
    n_right = sum(r["right"] for r in rows)
    oracle = sum((0.0 if m <= n_right else (m - n_right) / m) for m in range(1, n + 1)) / n
    return {
        "points": [(m / n, r) for m, r in enumerate(risks, 1)],
        "aurc": aurc, "oracle_aurc": oracle, "base_risk": err_prev / n, "steps": steps,
    }


def operating_point(rows, keep_fn):
    """Coverage, risk, precision for a boolean acceptance predicate keep_fn(row)."""
    n = len(rows)
    kept = [r for r in rows if keep_fn(r)]
    m = len(kept)
    if m == 0:
        return {"n": 0, "total": n, "coverage": 0.0, "risk": float("nan"), "precision": float("nan"), "errors": 0}
    err = sum(not r["right"] for r in kept)
    return {"n": m, "total": n, "coverage": m / n, "risk": err / m, "precision": 1.0 - err / m, "errors": err}


def policy_table(rows, k=K):
    """Evaluate all pre-registered operating points on `rows`."""
    taus = list(range(k, (k // 2), -1))  # e.g. [5, 4, 3] for k=5, [3, 2] for k=3
    out = []
    for t in taus:
        out.append(("agree", f">={t}/{k}" if t < k else f"{k}/{k}",
                    operating_point(rows, lambda r, t=t: (not r["tied"]) and r["top_count"] >= t)))
    out.append(("agree", "all (100%)", operating_point(rows, lambda r: True)))
    out.append(("flag_same", "any non-same", operating_point(rows, lambda r: r["flag_same_pass"])))
    for t in taus:
        out.append(("agree+flag_same", f"non-same & >={t}/{k}" if t < k else f"non-same & {k}/{k}",
                    operating_point(rows, lambda r, t=t: r["flag_same_pass"] and r["top_count"] >= t)))
    return out


def best_coverage_at_risk(table_rows, max_risk):
    """Highest coverage among pre-registered operating points whose risk <= max_risk (and n > 0)."""
    ok = [(pol, label, op) for pol, label, op in table_rows if op["n"] > 0 and op["risk"] <= max_risk]
    return max(ok, key=lambda x: (x[2]["coverage"], -x[2]["risk"])) if ok else None


def scene_bootstrap(rows, stat_fn, draws=DRAWS):
    """95% bootstrap interval by resampling the 25 scene ids with replacement."""
    by_id = {}
    for r in rows:
        by_id.setdefault(r["id"], []).append(r)
    ids = sorted(by_id)
    if len(ids) != 25:
        rng = np.random.default_rng(0)
        draws = rng.integers(0, len(ids), (2000, len(ids)))
    vals = []
    for draw in draws:
        sample = [r for idx in draw for r in by_id[ids[idx]]]
        v = stat_fn(sample)
        if not math.isnan(v):
            vals.append(v)
    if not vals:
        return (float("nan"), float("nan"))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return (float(lo), float(hi))


# --- API & local runners with strict caching and spend cap ---

def cached_new_luna_spend(cache=CACHE):
    total = 0.0
    for p in sorted((cache / "luna").glob("run_*.json")) if (cache / "luna").exists() else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        total += sum(test3.dollars(r.get("usage") or {}) for r in d.values())
    return total


def ask_luna(p):
    """Exact Test 3b request, catching Azure BadRequestError (content filter) as ValueError for retry/invalid."""
    try:
        return test3b.ask(p)
    except openai.BadRequestError as e:
        print(f"luna {p['key']}: request refused ({str(e)[:120]})", flush=True)
        raise ValueError(str(e)) from e


def ask_qwen(p):
    """Exact Test 3b request (Photo 1 enlarged, same prompt & schema) routed to local Ollama Qwen."""
    return test3b.ask(p)


def run_luna(todo, runs_to_do=(2, 3, 4, 5), cache=CACHE, cap=CAP, workers=WORKERS, ask_fn=ask_luna):
    """Run missing Luna calls concurrently, caching after every item and stopping at `cap` dollars."""
    saved_env = {k: os.environ.get(k) for k in ("REWALK_VLM_REASONING", "REWALK_VLM_DETAIL", "REWALK_VLM_BASE_URL", "REWALK_VLM_MODEL", "REWALK_VLM_THINK")}
    saved_retries = llm.MAX_RETRIES
    for k in ("REWALK_VLM_BASE_URL", "REWALK_VLM_MODEL", "REWALK_VLM_THINK"):
        os.environ.pop(k, None)
    os.environ["REWALK_VLM_REASONING"] = "high"
    os.environ["REWALK_VLM_DETAIL"] = "high"
    llm.MAX_RETRIES = 0
    lock = threading.Lock()
    spent = [cached_new_luna_spend(cache)]
    stop_flag = [False]
    try:
        for n in runs_to_do:
            path = cache / "luna" / f"run_{n}.json"
            done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            missing = [p for p in todo if p["key"] not in done]
            if not missing:
                print(f"luna run {n}: all {len(todo)} cached", flush=True)
                continue
            print(f"luna run {n}: {len(missing)} calls to make (new spend so far ${spent[0]:.3f}, cap ${cap:.2f})", flush=True)
            path.parent.mkdir(parents=True, exist_ok=True)

            def work(p):
                with lock:
                    if stop_flag[0] or spent[0] >= cap:
                        stop_flag[0] = True
                        return None
                rec = test3.ask_twice(ask_fn, p)
                cost = test3.dollars(rec["usage"])
                with lock:
                    done[p["key"]] = rec
                    spent[0] += cost
                    path.write_text(json.dumps(done, indent=1), encoding="utf-8")
                    if spent[0] >= cap:
                        stop_flag[0] = True
                print(f"luna run {n} {p['key']}: {rec['verdict']} ({rec['usage']['seconds']:.1f}s, ${spent[0]:.3f})", flush=True)
                return rec

            with ThreadPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(work, p) for p in missing]
                for fut in as_completed(futs):
                    fut.result()
            if stop_flag[0]:
                raise SystemExit(f"stopped: Luna new spend ${spent[0]:.3f} reached cap ${cap:.2f}")
    finally:
        llm.MAX_RETRIES = saved_retries
        for k, v in saved_env.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def run_qwen(todo, runs_to_do=(1, 2, 3, 4, 5), cache=CACHE, ask_fn=ask_qwen):
    """Run missing local Qwen 3.5 4B (thinking off) calls sequentially, caching after every item."""
    keys = ("REWALK_VLM_REASONING", "REWALK_VLM_DETAIL", "REWALK_VLM_BASE_URL", "REWALK_VLM_MODEL",
            "REWALK_VLM_THINK", "REWALK_VLM_NUM_CTX", "REWALK_VLM_TEMPERATURE")
    saved = {k: os.environ.get(k) for k in keys}
    for k in keys:
        os.environ.pop(k, None)
    os.environ.update({"REWALK_VLM_BASE_URL": "http://localhost:11434", "REWALK_VLM_MODEL": "qwen3.5:4b",
                       "REWALK_VLM_THINK": "0", "REWALK_VLM_NUM_CTX": "32768"})
    try:
        for n in runs_to_do:
            path = cache / "qwen" / f"run_{n}.json"
            done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            missing = [p for p in todo if p["key"] not in done]
            if not missing:
                print(f"qwen run {n}: all {len(todo)} cached", flush=True)
                continue
            print(f"qwen run {n}: {len(missing)} local calls to make", flush=True)
            path.parent.mkdir(parents=True, exist_ok=True)
            for idx, p in enumerate(missing, 1):
                rec = test3.ask_twice(ask_fn, p)
                done[p["key"]] = rec
                path.write_text(json.dumps(done, indent=1), encoding="utf-8")
                print(f"qwen run {n} [{idx}/{len(missing)}] {p['key']}: {rec['verdict']} ({rec['usage']['seconds']:.1f}s)", flush=True)
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def load_runs(model, todo, cache=CACHE, luna_run1=LUNA_RUN1):
    """Load all complete cached runs for `model` (list of dicts)."""
    out = []
    for n in range(1, K + 1):
        path = luna_run1 if (model == "luna" and n == 1) else (cache / model / f"run_{n}.json")
        if not path.exists():
            continue
        d = json.loads(path.read_text(encoding="utf-8"))
        if all(p["key"] in d for p in todo):
            out.append((n, d))
    return out


def build_rows(todo, runs):
    """Build per-pair aggregated rows from `runs` = [(run_no, dict), ...]."""
    rows = []
    for p in todo:
        ans = [d[p["key"]] for _, d in runs]
        agg = summarize_votes(ans, p["expected"])
        rows.append({"key": p["key"], "id": p["id"], "category": p["category"], "expected": p["expected"], **agg})
    return rows


def load_meridian_rows(csv_path=MERIDIAN_CSV):
    """Free cross-check on Test 2 Meridian cached runs (231 matched real pairs, k=3)."""
    if not csv_path.exists():
        return []
    grouped = {}
    with open(csv_path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["match_right"] != "True" or r["status"] != "replaced":
                continue
            key = f"{r['level']}/{r['set']}/{r['photo']}"
            grouped.setdefault(key, {"id": r["item_id"], "category": r["expected"], "expected": r["expected"], "runs": {}})
            grouped[key]["runs"][int(r["run"])] = {"verdict": r["verdict"] or None, "same_item": r["same_item"]}
    rows = []
    for key in sorted(grouped):
        g = grouped[key]
        if set(g["runs"]) != {1, 2, 3}:
            continue
        ans = [g["runs"][i] for i in (1, 2, 3)]
        rows.append({"key": key, "id": g["id"], "category": g["category"], "expected": g["expected"],
                     **summarize_votes(ans, g["expected"])})
    return rows


# --- plotting ---

def plot_risk_coverage(model_data, path):
    """Two-panel Risk-Coverage figure: left = all 125 Dallas pairs, right = 100 scored Dallas pairs."""
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)
    fig.patch.set_facecolor(SURFACE)
    splits = [("All 125 Dallas pairs (incl. 25 same redraws)", lambda rows: rows),
              ("100 scored Dallas pairs (minor / mod / sev / rep)", lambda rows: [r for r in rows if r["category"] != "same"])]
    colors = {"luna": C_LUNA, "qwen": C_QWEN}
    names = {"luna": "Luna (gpt-6-luna, high)", "qwen": "Qwen3.5 4B (local, no-think)"}

    for ax, (title, filt) in zip(axes, splits):
        ax.set_facecolor(SURFACE)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color("#c8c8c2")
        ax.grid(True, color="#e6e6e0", lw=0.8)
        ax.axhline(0.05, color=C_BAD, lw=1.1, ls="--", label="5% risk target (95% prec.)")

        for m, rows in model_data.items():
            sub = filt(rows)
            k = sub[0]["k"]
            rc = risk_coverage_curve(sub)
            xs = [p[0] * 100 for p in rc["points"]]
            ys = [p[1] for p in rc["points"]]
            ax.plot(xs, ys, color=colors[m], lw=2.0, label=f"{names[m]} vote agree (AURC {rc['aurc']:.3f})")
            # Plot discrete threshold markers for agree
            for st in rc["steps"]:
                ax.scatter([st["coverage"] * 100], [st["risk"]], color=colors[m], s=32, zorder=4)
            # Plot combined agree + flag_same operating point at k/k (unanimous non-same)
            op = operating_point(sub, lambda r, k=k: r["flag_same_pass"] and r["top_count"] == k)
            if op["n"] > 0:
                ax.scatter([op["coverage"] * 100], [op["risk"]], color=colors[m], marker="*", s=170,
                           edgecolor=INK, linewidth=0.8, zorder=5,
                           label=f"{m.title()} non-same & {k}/{k} ({op['coverage']*100:.0f}% cov, {op['risk']*100:.1f}% risk)")
            if m == "luna":
                # Oracle curve for Luna
                n = len(sub)
                n_r = sum(r["right"] for r in sub)
                ox = [i / n * 100 for i in range(1, n + 1)]
                oy = [0.0 if i <= n_r else (i - n_r) / i for i in range(1, n + 1)]
                ax.plot(ox, oy, color=C_ORACLE, lw=1.1, ls=":", label=f"Oracle (Luna, AURC {rc['oracle_aurc']:.3f})")

        ax.set_title(title, fontsize=10.5, loc="left", color=INK)
        ax.set_xlabel("Coverage (% of report auto-approved)", fontsize=9.5, color=MUTED)
        ax.set_xlim(0, 103)
        ax.set_ylim(-0.01, 0.35)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: f"{y*100:.0f}%"))
        ax.legend(fontsize=7.5, frameon=False, loc="upper left")

    axes[0].set_ylabel("Risk (error rate among auto-approved)", fontsize=9.5, color=MUTED)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)


def plot_agreement_breakdown(model_data, path):
    """Stacked bar chart of unanimous (k/k) right vs wrong, plus split (<k/k) right vs wrong, by category."""
    models = list(model_data)
    fig, axes = plt.subplots(1, len(models), figsize=(5.8 * len(models), 4.2), sharey=True)
    if len(models) == 1:
        axes = [axes]
    fig.patch.set_facecolor(SURFACE)
    titles = {"luna": "Luna (k=5, Dallas)", "qwen": "Qwen3.5 4B (k=5, Dallas)"}

    for ax, m in zip(axes, models):
        rows = model_data[m]
        k = rows[0]["k"]
        ax.set_facecolor(SURFACE)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color("#c8c8c2")
        ax.grid(True, axis="y", color="#e6e6e0", lw=0.8)

        x = np.arange(len(ALL_CATS))
        buckets = {
            f"Unanimous ({k}/{k}) right": [sum(r["category"] == c and (not r["tied"]) and r["top_count"] == k and r["right"] for r in rows) for c in ALL_CATS],
            f"Split (<{k}/{k}) right": [sum(r["category"] == c and (r["tied"] or r["top_count"] < k) and r["right"] for r in rows) for c in ALL_CATS],
            f"Split (<{k}/{k}) wrong": [sum(r["category"] == c and (r["tied"] or r["top_count"] < k) and (not r["right"]) for r in rows) for c in ALL_CATS],
            f"Unanimous ({k}/{k}) WRONG": [sum(r["category"] == c and (not r["tied"]) and r["top_count"] == k and (not r["right"]) for r in rows) for c in ALL_CATS],
        }
        cols = [C_GOOD, "#7cc69c", "#f4a261", C_BAD]
        bot = np.zeros(len(ALL_CATS))
        for (lbl, vals), col in zip(buckets.items(), cols):
            v = np.array(vals)
            ax.bar(x, v, 0.58, bottom=bot, color=col, label=lbl)
            bot += v
        ax.set_xticks(x, ALL_CATS)
        ax.set_ylim(0, 26.5)
        ax.set_title(titles.get(m, m), fontsize=10.5, loc="left", color=INK)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, 1.04))
    axes[0].set_ylabel("Pairs (out of 25 per category)", fontsize=9.5, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)


# --- reporting ---

def fmt_pct(v):
    return "-" if math.isnan(v) else f"{v*100:.1f}%"


def fmt_ci(v, ci):
    if math.isnan(v):
        return "-"
    return f"{v*100:.1f}% ({ci[0]*100:.1f}-{ci[1]*100:.1f})"


def write_outputs(todo, runs_by_model, meridian_rows, out=OUT, fig=FIG):
    out.mkdir(parents=True, exist_ok=True)
    model_rows = {m: build_rows(todo, rs) for m, rs in runs_by_model.items() if rs}

    lines = [
        "# Test 5: selective prediction — how much can be automated safely?",
        "",
        'Rules: plan.md, "Test 5 rules: selective prediction — how much can be automated safely? (fixed before running, 2026-12-01)". '
        "Uses Test 3b's exact describe-then-compare prompt, schema, and Lanczos-enlarged Photo 1 on the 125 Dallas pairs "
        "(100 scored: minor, moderate, severe, repaired; plus 25 `same` AI redraws). "
        "95% intervals resample the 25 Dallas photos (2000 draws, seed 0).",
        "",
    ]

    # 1. Single-run vs majority-vote accuracy
    if model_rows:
        lines += ["## 1. Single-run vs majority-vote accuracy (Dallas)", "",
                  "| model | runs | minor /25 | moderate /25 | severe /25 | repaired /25 | **scored /100** | same /25 (check) | all /125 |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for m, rs in runs_by_model.items():
            if not rs:
                continue
            per_run_100 = []
            for n, d in rs:
                cs = [sum(d[p["key"]]["verdict"] == p["expected"] for p in todo if p["category"] == c) for c in test3.CATS]
                sm = sum(d[p["key"]]["verdict"] == "same" for p in todo if p["category"] == "same")
                s100 = sum(cs)
                per_run_100.append((cs, sm, s100))
                lines.append(f"| {m} | run {n} | {cs[0]} | {cs[1]} | {cs[2]} | {cs[3]} | {s100} | {sm} | {s100 + sm} |")
            m_cs = [sum(x[0][i] for x in per_run_100) / len(per_run_100) for i in range(4)]
            m_sm = sum(x[1] for x in per_run_100) / len(per_run_100)
            m_100 = sum(x[2] for x in per_run_100) / len(per_run_100)
            lines.append(f"| {m} | mean ({len(rs)} runs) | {m_cs[0]:.1f} | {m_cs[1]:.1f} | {m_cs[2]:.1f} | {m_cs[3]:.1f} | **{m_100:.1f}** | {m_sm:.1f} | {m_100 + m_sm:.1f} |")
            rows = model_rows[m]
            maj_cs = [sum(r["right"] for r in rows if r["category"] == c) for c in test3.CATS]
            maj_sm = sum(r["right"] for r in rows if r["category"] == "same")
            maj_100 = sum(maj_cs)
            lines.append(f"| **{m}** | **majority ({len(rs)} runs)** | **{maj_cs[0]}** | **{maj_cs[1]}** | **{maj_cs[2]}** | **{maj_cs[3]}** | **{maj_100}** | **{maj_sm}** | **{maj_100 + maj_sm}** |")

        # 2. Unanimous agreement & overconfidence
        lines += ["", "## 2. Unanimous agreement & overconfidence (all 125 pairs / 100 scored pairs)", "",
                  "| model | split | k | unanimous (k/k) | unanimous error rate (overconfidence) | split (<k/k) error rate | AURC | Oracle AURC | base error |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for m, rows in model_rows.items():
            k = rows[0]["k"]
            for sname, sub in [("all 125", rows), ("scored 100", [r for r in rows if r["category"] != "same"])]:
                unam = [r for r in sub if (not r["tied"]) and r["top_count"] == k]
                splt = [r for r in sub if r["tied"] or r["top_count"] < k]
                u_err = (sum(not r["right"] for r in unam) / len(unam)) if unam else float("nan")
                s_err = (sum(not r["right"] for r in splt) / len(splt)) if splt else float("nan")
                rc = risk_coverage_curve(sub)
                aurc_ci = scene_bootstrap(sub, lambda s: risk_coverage_curve(s)["aurc"])
                lines.append(f"| {m} | {sname} | {k} | {len(unam)}/{len(sub)} ({len(unam)/len(sub)*100:.1f}%) | "
                             f"{sum(not r['right'] for r in unam)}/{len(unam)} ({fmt_pct(u_err)}) | "
                             f"{sum(not r['right'] for r in splt)}/{len(splt)} ({fmt_pct(s_err)}) | "
                             f"{rc['aurc']:.3f} ({aurc_ci[0]:.3f}-{aurc_ci[1]:.3f}) | {rc['oracle_aurc']:.3f} | {rc['base_risk']*100:.1f}% |")

        # 3. Selective-prediction operating points (both splits)
        rc_csv_rows = []
        for sname, filt in [("All 125 Dallas pairs (includes 25 same redraws)", lambda rs: rs),
                            ("100 scored Dallas pairs", lambda rs: [r for r in rs if r["category"] != "same"])]:
            lines += ["", f"## 3. Selective prediction — {sname}", "",
                      "| model | policy | rule | auto-approved | coverage (95% CI) | risk / error (95% CI) | precision |",
                      "|---|---|---|---|---|---|---|"]
            for m, rows in model_rows.items():
                sub = filt(rows)
                k = sub[0]["k"]
                pt = policy_table(sub, k=k)
                for pol, label, op in pt:
                    if pol == "agree" and label == "all (100%)":
                        pred = lambda r: True
                    elif pol == "agree":
                        t = int(label.lstrip(">=").split("/")[0])
                        pred = lambda r, t=t: (not r["tied"]) and r["top_count"] >= t
                    elif pol == "flag_same":
                        pred = lambda r: r["flag_same_pass"]
                    else:
                        t = int(label.split("& ")[1].lstrip(">=").split("/")[0])
                        pred = lambda r, t=t: r["flag_same_pass"] and r["top_count"] >= t
                    cov_ci = scene_bootstrap(sub, lambda s, f=pred: operating_point(s, f)["coverage"])
                    risk_ci = scene_bootstrap(sub, lambda s, f=pred: operating_point(s, f)["risk"])
                    lines.append(f"| {m} | {pol} | {label} | {op['n']}/{op['total']} ({op['errors']} err) | "
                                 f"{fmt_ci(op['coverage'], cov_ci)} | {fmt_ci(op['risk'], risk_ci)} | {fmt_pct(op['precision'])} |")
                    rc_csv_rows.append({"split": sname, "model": m, "policy": pol, "rule": label, "n": op["n"],
                                        "total": op["total"], "errors": op["errors"], "coverage": round(op["coverage"], 4),
                                        "risk": "" if math.isnan(op["risk"]) else round(op["risk"], 4)})
                best5 = best_coverage_at_risk(pt, 0.05)
                best10 = best_coverage_at_risk(pt, 0.10)
                b5 = f"{best5[0]} ({best5[1]}): {best5[2]['coverage']*100:.1f}% cov at {best5[2]['risk']*100:.1f}% risk" if best5 else "none reached <= 5% risk"
                b10 = f"{best10[0]} ({best10[1]}): {best10[2]['coverage']*100:.1f}% cov at {best10[2]['risk']*100:.1f}% risk" if best10 else "none reached <= 10% risk"
                lines.append(f"| **{m} best** | <=5% risk | {b5} | | <=10% risk | {b10} | |")

        # 4. Cost and time
        lines += ["", "## 4. Cost and time", ""]
        for m, rs in runs_by_model.items():
            if not rs:
                continue
            recs = [r for _, d in rs for r in d.values()]
            n = len(recs) or 1
            tin = sum(r["usage"].get("tokens_in", 0) for r in recs) / n
            tout = sum(r["usage"].get("tokens_out", 0) for r in recs) / n
            r_tok = sum(r["usage"].get("reasoning_tokens", 0) for r in recs) / n
            sec = sum(r["usage"].get("seconds", 0) for r in recs) / n
            cost_call = (tin * test3.PRICE[0] + tout * test3.PRICE[1]) / 1e6 if m == "luna" else 0.0
            lines.append(f"- **{m} ({len(rs)} runs, {len(recs)} answers):** {tin:.0f} in, {tout:.0f} out ({r_tok:.0f} reasoning), {sec:.1f} s/call.")
            if m == "luna":
                lines.append(f"  - Per 100 pairs: k=1 ${cost_call*100:.3f}, k=3 ${cost_call*300:.3f}, k=5 ${cost_call*500:.3f}. "
                             f"Per 26-item report: k=1 ${cost_call*26:.4f}, k=3 ${cost_call*78:.4f}, k=5 ${cost_call*130:.4f}. "
                             f"New Luna spend in Test 5 cache: ${cached_new_luna_spend():.3f} (cap ${CAP:.2f}).")
            else:
                lines.append(f"  - Free (local Ollama). Sequential time per 26-item report: k=1 {sec*26/60:.1f} min, k=3 {sec*78/60:.1f} min, k=5 {sec*130/60:.1f} min.")

        # 5. Unanimous misses list
        lines += ["", "## 5. Unanimous (k/k) misses (where the model is confidently wrong)", "",
                  "| model | pair | category | expected | unanimous verdict | sample reason (run 1) |", "|---|---|---|---|---|---|"]
        for m, rows in model_rows.items():
            k = rows[0]["k"]
            r1 = runs_by_model[m][0][1]
            for r in rows:
                if (not r["tied"]) and r["top_count"] == k and (not r["right"]):
                    reason = (r1[r["key"]].get("reason") or "").replace("|", "/").replace("\n", " ")[:180]
                    lines.append(f"| {m} | {r['key']} | {r['category']} | {r['expected']} | {r['majority']} | {reason} |")

        # Write CSVs and figures
        with open(out / "risk_coverage.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["split", "model", "policy", "rule", "n", "total", "errors", "coverage", "risk"])
            w.writeheader()
            w.writerows(rc_csv_rows)

        with open(out / "per_pair.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            hdr = ["pair", "id", "category", "expected"]
            for m, rs in runs_by_model.items():
                if not rs:
                    continue
                hdr += [f"{m}_run{n}" for n, _ in rs] + [f"{m}_maj", f"{m}_agree", f"{m}_right", f"{m}_flag_same_pass"]
            w.writerow(hdr)
            by_m = {m: {r["key"]: r for r in rows} for m, rows in model_rows.items()}
            for p in todo:
                row = [p["key"], p["id"], p["category"], p["expected"]]
                for m, rs in runs_by_model.items():
                    if not rs:
                        continue
                    r = by_m[m][p["key"]]
                    row += [d[p["key"]]["verdict"] for _, d in rs] + [r["majority"], f"{r['top_count']}/{r['k']}", r["right"], r["flag_same_pass"]]
                w.writerow(row)

        plot_risk_coverage(model_rows, fig / "risk_coverage.png")
        plot_agreement_breakdown(model_rows, fig / "agreement_breakdown.png")

    # 6. Free Meridian Test 2 cross-check
    if meridian_rows:
        rc_m = risk_coverage_curve(meridian_rows)
        pt_m = policy_table(meridian_rows, k=3)
        unam = [r for r in meridian_rows if (not r["tied"]) and r["top_count"] == 3]
        lines += [
            "", "## 6. Free cross-check: Meridian Test 2 (231 matched pairs, k=3, old prompt, cached)", "",
            f"Unanimous (3/3): {len(unam)}/231 ({len(unam)/231*100:.1f}%), unanimous error rate: "
            f"{sum(not r['right'] for r in unam)}/{len(unam)} ({sum(not r['right'] for r in unam)/len(unam)*100:.1f}%). "
            f"AURC: {rc_m['aurc']:.3f} (Oracle {rc_m['oracle_aurc']:.3f}, base error {rc_m['base_risk']*100:.1f}%).", "",
            "| policy | rule | auto-approved | coverage | risk / error | precision |", "|---|---|---|---|---|---|",
        ]
        for pol, label, op in pt_m:
            lines.append(f"| {pol} | {label} | {op['n']}/{op['total']} ({op['errors']} err) | {fmt_pct(op['coverage'])} | {fmt_pct(op['risk'])} | {fmt_pct(op['precision'])} |")

    lines += ["", "## Caveats", "",
              "- All 125 Dallas photos are AI-edited copies of 25 report photos, so intervals are wide (25 scenes).",
              "- The 25 `same` photos are AI redraws, not truly unchanged photos; some redraws introduce real visual differences.",
              "- Luna uses Test 3b's exact `high` reasoning and `detail: high` settings; Qwen3.5 4B runs locally with thinking off and default sampling.",
              ""]
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="Make paid Luna calls (runs 2..5, cap $0.60)")
    ap.add_argument("--qwen", action="store_true", help="Make free local Ollama Qwen3.5 4B calls (runs 1..5)")
    ap.add_argument("--runs", type=int, default=K, help="Number of runs (default 5)")
    ap.add_argument("--limit", type=int, default=0, help="Optional pair limit for a smoke test")
    args = ap.parse_args(argv)

    todo = test3b.all_pairs()
    assert len(todo) == 125, len(todo)
    subset = todo[:args.limit] if args.limit else todo

    if args.go:
        run_luna(subset, runs_to_do=tuple(range(2, args.runs + 1)))
    if args.qwen:
        run_qwen(subset, runs_to_do=tuple(range(1, args.runs + 1)))

    runs_by_model = {m: load_runs(m, todo) for m in ("luna", "qwen")}
    meridian = load_meridian_rows()
    write_outputs(todo, runs_by_model, meridian)
    print("wrote", OUT / "summary.md")


if __name__ == "__main__":
    main()

