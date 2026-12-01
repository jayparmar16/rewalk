"""Test 3b: a describe-then-compare verdict prompt for Luna on the Dallas set. Rules: plan.md, "Test 3b rules".

Run from the repo root: PYTHONUTF8=1 uv run python scripts/test3b.py
Reuses Test 3's pairs, retry, cache and scoring (scripts/test3.py). Cache: runs/test3_cache/luna_high_v2/. Outputs: results/test3b/.
"""
import csv
import os
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test3  # noqa: E402
from rewalk import llm, verdict  # noqa: E402

OUT = test3.ROOT / "results" / "test3b"
MODEL = "luna_high_v2"
SYSTEM = ("You are a building condition assessor comparing two photos of the same spot taken years apart. Photo 1 (OLD) is from the earlier "
          "report and may be smaller, blurrier or faded. Photo 2 (NEW) is from a recent visit.")
PROMPT = """What the old report said about Photo 1: {system}; {deficiency}; {recommendation}
This text describes Photo 1 only. Do not answer from it; answer from what differs between the two photos.

Work in this order:
1. Same item? Use the fixed things around it. The camera may have moved.
2. Photo 1: describe the item's damage: what it is, where, and how much of the item it covers.
3. Photo 2: describe the same, in the same way. Scan the item part by part.
4. Differences: list every difference in the damage. New damage, damage that has grown (bigger, longer, wider, more of it), or damage that is gone, filled, patched or replaced. Compare how much damage there is, not only whether it is there: damage that was already there can still get worse. Ignore differences in sharpness, light, colour, angle or framing.
5. Verdict:
   - worse: any damage is new or has grown, even a little.
   - repaired: damage from Photo 1 is gone, filled, patched, replaced or refinished.
   - same: you found no difference in the damage.
   - cant_tell: not the same item, or the item can't be seen."""
SCHEMA = {"type": "object", "properties": {"photo1_damage": {"type": "string"}, "photo2_damage": {"type": "string"}, "differences": {"type": "string"},
                                           "same_item": {"type": "string", "enum": verdict.SAME_ITEM}, "verdict": {"type": "string", "enum": verdict.VERDICT}},
          "required": ["photo1_damage", "photo2_damage", "differences", "same_item", "verdict"], "additionalProperties": False}


def all_pairs():
    """Test 3's 100 scored pairs plus the 25 "same" pairs (check only), each with this test's prompt."""
    ctx = {r["id"]: r for r in test3.read_csv(test3.ROOT / "data" / "report_context_dallas.csv")}
    out = []
    for r in test3.read_csv(test3.DATA / "answer_key.csv"):
        c = ctx[r["report_photo"]]
        out.append({"key": f"{r['report_photo']}|{r['category']}", "id": r["report_photo"], "category": r["category"],
                    "expected": "same" if r["category"] == "same" else test3.EXPECT[r["category"]],
                    "old": test3.ROOT / r["source"], "new": test3.DATA / r["photo"],
                    "prompt": PROMPT.format(system=c["system"], deficiency=c["deficiency"], recommendation=c["recommendation"])})
    order = ["same"] + test3.CATS
    return sorted(out, key=lambda p: (p["id"], order.index(p["category"])))


def ask(p):
    new = Image.open(p["new"]).convert("RGB")
    old = Image.open(p["old"]).convert("RGB").resize(new.size, Image.LANCZOS)  # Photo 1 enlarged to Photo 2's size
    a = llm.ask_json(p["prompt"], [old, new], SCHEMA, labels=test3.LABELS, system=SYSTEM)
    if isinstance(a, dict):
        a["reason"] = f"P1: {a.get('photo1_damage', '')} | P2: {a.get('photo2_damage', '')} | DIFF: {a.get('differences', '')}"
    return a


def main():
    todo = all_pairs()
    assert len(todo) == 125, len(todo)
    os.environ["REWALK_VLM_DETAIL"] = "high"
    old_setting = test3.setting
    test3.setting = lambda model: {"REWALK_VLM_REASONING": "high"}  # Luna, high reasoning
    try:
        runs = test3.run_model(MODEL, 1, todo, ask=ask, spent=[0.0])
    finally:
        test3.setting = old_setting
    done = runs[0]
    scored = [p for p in todo if p["category"] != "same"]
    import json
    v1 = [json.loads((test3.CACHE / "luna_high" / f"run_{n}.json").read_text(encoding="utf-8")) for n in (1, 2, 3)]
    OUT.mkdir(parents=True, exist_ok=True)
    s = ["# Test 3b: a describe-then-compare prompt for Luna (high reasoning), Dallas set", "",
         "Rules: plan.md, \"Test 3b rules\". 1 run. The same 100 scored pairs as Test 3, plus the 25 \"same\" pairs as a check only.", "",
         "| prompt | minor | moderate | severe | repaired | all 100 |", "|---|---|---|---|---|---|"]
    def right(d, c):
        return sum(d[p["key"]]["verdict"] == p["expected"] for p in scored if p["category"] == c)
    for n, d in enumerate(v1, 1):
        s.append(f"| Test 3 prompt, run {n} | " + " | ".join(f"{right(d, c)}/25" for c in test3.CATS) + f" | {sum(right(d, c) for c in test3.CATS)}/100 |")
    s.append("| **Test 3b prompt** | " + " | ".join(f"**{right(done, c)}/25**" for c in test3.CATS) + f" | **{sum(right(done, c) for c in test3.CATS)}/100** |")
    same = Counter(str(done[p["key"]]["verdict"]) for p in todo if p["category"] == "same")
    s += ["", f"Check only, the 25 \"same\" pairs (AI redraws, not truly unchanged): {dict(same)}.", "",
          "| category | worse | repaired | same | cant_tell | invalid |", "|---|---|---|---|---|---|"]
    for c in ["same"] + test3.CATS:
        cnt = Counter(str(done[p["key"]]["verdict"]) for p in todo if p["category"] == c)
        s.append(f"| {c} | " + " | ".join(str(cnt[v]) for v in ("worse", "repaired", "same", "cant_tell", "None")) + " |")
    line, _ = test3.usage_line([done])
    s += ["", f"Cost and time: {line}, ${sum(test3.dollars(r['usage']) for r in done.values()):.3f} in all.", "",
          "## Misses (scored pairs) and false alarms (same pairs)", "", "| pair | expected | answer | Luna's differences |", "|---|---|---|---|"]
    for p in todo:
        a = done[p["key"]]
        if a["verdict"] != p["expected"]:
            diff = a["reason"].split("DIFF: ")[-1].replace("|", "/").replace("\n", " ")[:260]
            s.append(f"| {p['key']} | {p['expected']} | {a['verdict']} | {diff} |")
    (OUT / "summary.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    with open(OUT / "per_pair.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", "category", "expected", "test3_run1", "test3b", "photo1_damage_photo2_damage_differences"])
        for p in todo:
            w.writerow([p["key"], p["category"], p["expected"], v1[0].get(p["key"], {}).get("verdict", ""), done[p["key"]]["verdict"], done[p["key"]]["reason"]])
    print("\n".join(s[:12]))


if __name__ == "__main__":
    main()
