"""Test 1f: a fairer cutoff for MegaLoc's #1 (own report left out for the negatives, 40 new negatives that set no cutoff).

Rules: plan.md, "Test 1f rules: a fairer cutoff for MegaLoc's #1 (fixed before running, 2026-12-01)". Run from the repo root: `uv run python scripts/test1f.py`.
No API call, no Ollama. MegaLoc vectors of the gallery and the 266 Test 1 photos come from runs/test1b_cache/; only the 40 new negatives are embedded
(once, cached in runs/test1f_cache/), so a re-run embeds nothing and writes identical files. Reuses the galleries, scoring and answer keys of scripts/test1.py and scripts/test1b.py.
Outputs go to results/test1f/ (names and ids, plus one contact sheet of the matched negatives).
"""
import csv
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import test1  # noqa: E402
import test1b  # noqa: E402
from rewalk import match, photos  # noqa: E402
from test1 import best_cutoff, is_right, md_table, pct, pick_with_cutoff, sha256, thumb  # noqa: E402
from test1b import ci_text, drop_negative_twins, scene_units  # noqa: E402

CACHE = ROOT / "runs" / "test1f_cache"
OUT = ROOT / "results" / "test1f"
N_NEW = 40
APP, T1B = 0.1889, 0.2801  # the app's cutoff now (Test 1) and Test 1b's
GALS = {"meridian": "Meridian", "dist": "Meridian + distractors"}
CUTS = ["app", "t1b", "new"]


# ---------- pure functions (tested in tests/test_test1f.py) ----------

def new_negatives(pool, used, n=N_NEW):
    """The new negatives: random.Random(1).sample of the pool without the ones already used."""
    used = set(used)
    return random.Random(1).sample([p for p in pool if p not in used], n)


def own_report_mask(gal_pdfs, reports):
    """(queries x gallery) True where the gallery photo comes from the query's own report."""
    return np.asarray(gal_pdfs)[None, :] == np.asarray(reports)[:, None]


def top1(sims, ids, banned=None):
    """[(gallery id, score)]: the best gallery photo of each query row, skipping the banned ones."""
    s = sims if banned is None else np.where(banned, -np.inf, sims)
    j = s.argmax(axis=1)
    return [(ids[k], float(s[i, k])) for i, k in enumerate(j)]


def cutoff_of(cal, g):
    """The Test 1 rule on the calibration queries; q[g] is (top-1 id, score)."""
    return best_cutoff([(q[g][1], q[g][0], q["acceptable"]) for q in cal])


def right_at(q, g, cutoff):
    return is_right(pick_with_cutoff(q[g][0], q[g][1], cutoff), q["acceptable"])


def decide(right_app, right_new):
    """The new cutoff replaces the app's only with more right; a tie keeps the app's."""
    return "new" if right_new > right_app else "app"


# ---------- the world: galleries, queries, vectors ----------

def load_world():
    """Same galleries and queries as Test 1b (new reader, 225 and 926 photos), plus the 40 new negatives and one similarity matrix."""
    negatives = test1.choose_negatives()
    neg_lines = [p.relative_to(ROOT).as_posix() for p in negatives]
    assert neg_lines == (ROOT / "results" / "test1" / "negatives.txt").read_text(encoding="utf-8").split(), "the negatives differ from Test 1's"
    new = new_negatives(test1.negative_pool(), negatives)
    mer, mer_imgs = test1b.read_pdf(test1b.MERIDIAN, "")
    dgal, dimgs = [], []
    for name in test1b.DISTRACTOR_PDFS:
        g, im = test1b.read_pdf(name, name + "/")
        dgal, dimgs = dgal + g, dimgs + im
    keep, removed = drop_negative_twins(dgal, np.stack([thumb(im) for im in dimgs]), {sha256(p) for p in negatives}, np.stack([thumb(Image.open(p)) for p in negatives]))
    gal, gimgs = mer + [dgal[i] for i in keep], mer_imgs + [dimgs[i] for i in keep]
    gid = [p["id"] for p in gal]
    qs = test1.build_queries(mer, np.stack([thumb(im) for im in mer_imgs]), {p["id"]: {p["id"]} for p in mer}, negatives)
    for q in qs:
        q["real"] = q["acceptable"] is not None
    nq = [{"key": f"neg/{p.parent.name}/{p.name}", "level": "neg", "photo": p.name, "path": p, "role": "new", "acceptable": None, "real": False,
           "edit": "negative", "item_id": ""} for p in new]
    z = np.load(test1b.CACHE / "emb_megaloc.npz")
    assert z["keys"].tolist() == gid + [q["key"] for q in qs], "Test 1b's MegaLoc cache does not match this gallery"
    f = CACHE / "emb_megaloc.npz"
    if f.exists() and np.load(f)["keys"].tolist() == [q["key"] for q in nq]:
        nv = np.load(f)["vecs"]
        print("Embedded 0 new photos (cache).")
    else:
        print(f"Embedding {len(nq)} new negatives with megaloc ...", flush=True)
        nv = match.EMBEDDERS["megaloc"]([photos.load_image(q["path"]) for q in nq])
        match.free()
        CACHE.mkdir(parents=True, exist_ok=True)
        np.savez(f, keys=np.array([q["key"] for q in nq]), vecs=nv)
    sims = np.concatenate([z["vecs"][len(gid):], nv]) @ z["vecs"][:len(gid)].T
    return dict(gal=gal, gid=gid, gimg=dict(zip(gid, gimgs)), gthumbs=np.stack([thumb(im) for im in gimgs]), n_mer=len(mer), qs=qs + nq, sims=sims,
                n_removed=len(removed), neg_lines=neg_lines, new_lines=[p.relative_to(ROOT).as_posix() for p in new])


def fill_tops(w):
    """q[g] = the 1f top 1 (negatives never see their own report or their own twin), q["b_" + g] = Test 1b's top 1 (nothing left out)."""
    qs, gal, n_mer = w["qs"], w["gal"], w["n_mer"]
    banned = own_report_mask([p["pdf"] for p in gal], [q["path"].parent.name if q["edit"] == "negative" else "" for q in qs])
    for i, q in enumerate(qs):
        q["own"] = int(banned[i].sum())
        if q["edit"] == "negative":
            twins = drop_negative_twins(gal, w["gthumbs"], {sha256(q["path"])}, thumb(Image.open(q["path"]))[None])[1]
            q["twin"] = int(sum(not banned[i, t] for t in twins))  # twins in another report (a twin in its own report is already left out)
            banned[i, twins] = True
    for g, n in (("meridian", n_mer), ("dist", len(gal))):
        for q, a, b in zip(qs, top1(w["sims"][:, :n], w["gid"][:n], banned[:, :n]), top1(w["sims"][:, :n], w["gid"][:n])):
            q[g], q["b_" + g] = a, b


# ---------- numbers ----------

def luna_row():
    """Luna's numbers in Test 1b: right on mild+hard (with interval), on all 162, decoys matched, from results/test1b/per_photo.csv."""
    rows = [{"key": f"{r['level']}/{r['photo']}", "item_id": r["item_id"], "real": r["expected_verdict"] != "decoy", "level": r["level"], "ok": r["luna_right"] == "True"}
            for r in csv.DictReader(open(ROOT / "results" / "test1b" / "per_photo.csv", encoding="utf-8"))]
    mh = [r for r in rows if r["level"] != "aligned"]
    return [pct(sum(r["ok"] for r in mh), len(mh)) + f"; {ci_text(scene_units(mh, 'ok'))}", pct(sum(r["ok"] for r in rows), len(rows)),
            f"{sum(not r['ok'] for r in rows if not r['real'])} of {sum(not r['real'] for r in rows)}", "-"]


def sanity(scored, mh, cal):
    """Test 1b's way (nothing left out, the same 20 negatives): per gallery (cutoff, right on mild+hard, scored photos that differ from Test 1b, Test 1b's right on mild+hard)."""
    old = {f"{r['level']}/{r['photo']}": r for r in csv.DictReader(open(ROOT / "results" / "test1b" / "per_photo.csv", encoding="utf-8"))}
    out = {}
    for g in GALS:
        b, col = "b_" + g, f"{g}_megaloc_right_with_cutoff"
        c = cutoff_of(cal, b)
        diff = sum(right_at(q, b, c) != (old[q["key"]][col] == "True") for q in scored)
        out[g] = (c, sum(right_at(q, b, c) for q in mh), diff, sum(old[q["key"]][col] == "True" for q in mh))
    return out


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    w = load_world()
    fill_tops(w)
    qs, gal = w["qs"], w["gal"]
    cal = [q for q in qs if q["role"] == "cal"]
    scored = [q for q in qs if q["role"] == "scored"]
    mh = [q for q in scored if q["level"] != "aligned"]
    new = [q for q in qs if q["role"] == "new"]
    cal_neg = [q for q in cal if q["edit"] == "negative"]
    print(f"{len(cal)} calibration photos, {len(scored)} scored ({len(mh)} mild+hard), {len(new)} new negatives; gallery {len(gal)} (Meridian {w['n_mer']})")

    chk = sanity(scored, mh, cal)
    ok = chk["dist"][0] == T1B and chk["dist"][1] == 97 and chk["meridian"][0] == APP and all(c[1] == c[3] and not c[2] for c in chk.values())
    print("Check against Test 1b:", chk, "OK" if ok else "MISMATCH")

    cut = {g: {"app": APP, "t1b": T1B, "new": cutoff_of(cal, g)} for g in GALS}
    print("New cutoffs:", {g: cut[g]["new"] for g in GALS})
    for g in GALS:
        for k in CUTS:
            for q in qs:
                q[f"{g}_{k}"] = right_at(q, g, cut[g][k])
    stat = {}
    for g in GALS:
        for k in CUTS:
            col = f"{g}_{k}"
            lo = ci_text(scene_units(mh, col))
            stat[g, k] = dict(r108=sum(q[col] for q in mh), ci=lo, r162=sum(q[col] for q in scored), decoys=sum(not q[col] for q in scored if not q["real"]),
                              new=sum(not q[col] for q in new), cal=sum(q[col] for q in cal), calneg=sum(not q[col] for q in cal_neg))
    total = {k: stat["dist", k]["r162"] + len(new) - stat["dist", k]["new"] for k in CUTS}
    win = decide(total["app"], total["new"])
    print("Right on 162 + 40 new negatives (distractor gallery):", total, "->", "new cutoff" if win == "new" else "keep 0.1889")

    write(w, cut, stat, total, win, chk, ok, scored, mh, new, cal_neg)
    if not ok:
        sys.exit("The check against Test 1b does not match: see results/test1f/summary.md")


def write(w, cut, stat, total, win, chk, ok, scored, mh, new, cal_neg):
    qs, gal, gimg = w["qs"], w["gal"], w["gimg"]
    negs = cal_neg + new
    name = {"app": f"{APP} (the app now)", "t1b": f"{T1B} (Test 1b)", "new": f"{cut['dist']['new']} (new, distractor gallery)"}

    # negatives.csv
    with open(OUT / "negatives.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["set", "photo", "own_report", "own_report_photos_left_out", "twins_left_out"]
                    + [f"{g}_{c}" for g in GALS for c in ("top1", "score", "matched_app", "matched_t1b", "matched_new")] + ["t1b_dist_top1", "t1b_dist_score"])
        for q in negs:
            row = [q["role"], q["path"].relative_to(ROOT).as_posix(), q["path"].parent.name, q["own"], q["twin"]]
            for g in GALS:
                row += [q[g][0], f"{q[g][1]:.4f}"] + [not q[f"{g}_{k}"] for k in CUTS]
            wr.writerow(row + ([q["b_dist"][0], f"{q['b_dist'][1]:.4f}"] if q["role"] == "cal" else ["", ""]))
    # scored.csv
    with open(OUT / "scored.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["level", "photo", "item_id", "expected_verdict", "acceptable_ids"] + [f"{g}_{c}" for g in GALS for c in ("top1", "score", "top1_ok", "right_app", "right_t1b", "right_new")])
        for q in scored:
            row = [q["level"], q["photo"], q["item_id"], q["edit"], ";".join(sorted(q["acceptable"] or []))]
            for g in GALS:
                row += [q[g][0], f"{q[g][1]:.4f}", q["real"] and q[g][0] in q["acceptable"]] + [q[f"{g}_{k}"] for k in CUTS]
            wr.writerow(row)
    # calibration.csv
    with open(OUT / "calibration.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["key", "kind", "acceptable_ids"] + [f"{g}_{c}" for g in GALS for c in ("top1", "score", "top1_ok")])
        for q in qs:
            if q["role"] == "cal":
                wr.writerow([q["key"], q["edit"], ";".join(sorted(q["acceptable"] or []))] + [x for g in GALS for x in (q[g][0], f"{q[g][1]:.4f}", q["real"] and q[g][0] in q["acceptable"])])
    (OUT / "new_negatives.txt").write_text("\n".join(q["path"].relative_to(ROOT).as_posix() for q in new) + "\n", encoding="utf-8")

    # matched negatives and the contact sheet (distractor gallery)
    low = min(cut["dist"].values())
    hits = sorted((q for q in negs if q["dist"][1] >= low), key=lambda q: -q["dist"][1])
    which = lambda q, g: ", ".join(str(cut[g][k]) for k in CUTS if not q[f"{g}_{k}"]) or "none"  # noqa: E731
    sheet = []
    for q in hits:
        sheet.append((f"{q['role']} {q['path'].parent.name}/{q['path'].name}", f"#1 {q['dist'][0]}  score {q['dist'][1]:.3f}  matched at {which(q, 'dist')}",
                      photos.load_image(q["path"]), gimg[q["dist"][0]]))
    if sheet:
        contact_sheet(sheet, OUT / "matched_negatives.png")

    # summary.md
    s = ["# Test 1f results", "",
         "Rules: plan.md, \"Test 1f rules: a fairer cutoff for MegaLoc's #1 (fixed before running, 2026-12-01)\". Made by `scripts/test1f.py`. No API call, no Ollama. "
         "The new photos are AI-edited copies of the report photos, which are likely easier to match than field photos. Tests 1 to 1e (`results/test1` to `results/test1e`) are unchanged.", "",
         f"- Galleries as in Test 1b: **Meridian** = {w['n_mer']} photos, **Meridian + distractors** = {len(gal)} photos (decides). MegaLoc vectors come from Test 1b's cache.",
         f"- **Own report left out:** a negative is matched against the gallery without any photo of its own report (the 8 distractor PDFs; Meridian is not a source of negatives, so the Meridian gallery is not affected), "
         f"and without any photo that is the same picture as it (hash, or 32x24 correlation above 0.95; Test 1b's twin removal of the 20 calibration negatives stays). "
         f"Photos left out per negative on the distractor gallery: own report {min(q['own'] for q in negs)} to {max(q['own'] for q in negs)}; "
         f"the same picture in another report: {sum(q['twin'] for q in negs)} photos in all, for {sum(q['twin'] > 0 for q in negs)} of the {len(negs)} negatives.",
         f"- Calibration: {sum(q['role'] == 'cal' for q in qs) - len(cal_neg)} set_1 photos + the same {len(cal_neg)} negatives (own report left out), the Test 1 rule once per gallery. "
         f"Scored: {len(scored)} photos ({len(mh)} mild+hard, {sum(not q['real'] for q in scored)} decoys) plus {len(new)} new negatives "
         f"(`random.Random(1).sample` of Test 1's pool minus the 20; `new_negatives.txt`). The new negatives set no cutoff.",
         f"- Intervals are 95% bootstrap intervals over scenes (the 26 report items; each decoy its own unit), {test1b.DRAWS} draws, seed {test1b.SEED}. They are wide: the 156 real photos are 26 scenes.", "",
         "## Check against Test 1b (own report left out OFF, the same 20 negatives)", "",
         md_table(["gallery", "cutoff (Test 1b)", "cutoff here", "right on mild+hard (Test 1b)", "right here", "scored photos that differ from Test 1b's per_photo.csv"],
                  [[GALS[g], {"meridian": APP, "dist": T1B}[g], chk[g][0], f"{chk[g][3]}/108", f"{chk[g][1]}/108", chk[g][2]] for g in GALS]), "",
         "This check " + ("passes: the code reproduces Test 1b." if ok else "FAILS: the code does not reproduce Test 1b."), "",
         "## Cutoffs", "",
         md_table(["gallery", "Test 1b (own report allowed)", "new (own report left out)"], [[GALS[g], chk[g][0], cut[g]["new"]] for g in GALS]), "",
         "The 20 calibration negatives' top-1 scores on the distractor gallery, sorted:", "",
         f"- own report allowed (Test 1b): {', '.join(f'{x:.3f}' for x in sorted((q['b_dist'][1] for q in cal_neg), reverse=True))}",
         f"- own report left out: {', '.join(f'{x:.3f}' for x in sorted((q['dist'][1] for q in cal_neg), reverse=True))}", ""]
    nt = np.stack([thumb(Image.open(q["path"])) for q in negs])
    dup = [(f"{a['path'].parent.name}/{a['path'].name}", f"{b['path'].parent.name}/{b['path'].name}") for i, a in enumerate(negs) for j, b in enumerate(negs)
           if i < j and "new" in (a["role"], b["role"]) and (nt[i] @ nt[j] > test1.SAME_PICTURE or sha256(a["path"]) == sha256(b["path"]))]
    luna = luna_row()
    for g in ("dist", "meridian"):
        rows = [[name[k] if g == "dist" else f"{cut[g][k]} ({'the app now' if k == 'app' else 'Test 1b' if k == 't1b' else 'new, this gallery'})",
                 pct(stat[g, k]["r108"], len(mh)) + f"; {stat[g, k]['ci']}", pct(stat[g, k]["r162"], len(scored)),
                 f"{stat[g, k]['decoys']} of {sum(not q['real'] for q in scored)}", f"{stat[g, k]['new']} of {len(new)}"] for k in CUTS]
        if g == "dist":
            rows.append(["Luna (Test 1b, gpt-6-luna)"] + luna)
        s += [f"## Three cutoffs, {GALS[g]}" + (" (decides)" if g == "dist" else ""), "",
              md_table(["cutoff", "right on 108 mild+hard (95% interval)", "right on all 162", "decoys matched (of 6)", "new negatives matched (of 40)"], rows), ""]
    s += ["Right on 108 and 162 count a real photo as right with the right #1 at or above the cutoff, and a decoy as right with no match. "
          "A decoy or negative that is matched is a wrong match. The first choice in Test 1b is the 0.2801 row of the distractor gallery.", "",
          "Calibration photos (104, with the 20 negatives own-report-out) right at each cutoff, distractor gallery: "
          + ", ".join(f"{cut['dist'][k]}: {stat['dist', k]['cal']}" for k in CUTS) + f". Calibration negatives matched: "
          + ", ".join(f"{cut['dist'][k]}: {stat['dist', k]['calneg']} of {len(cal_neg)}" for k in CUTS) + ".", "",
          "## The app's cutoff (decides)", "",
          f"Of {APP} and the new cutoff {cut['dist']['new']} (distractor gallery), the one with more right on the 162 scored photos plus the 40 new negatives wins; a tie keeps {APP}.", "",
          md_table(["cutoff", "right on 162", "new negatives right (of 40)", "total (of 202)"],
                   [[name[k], stat["dist", k]["r162"], len(new) - stat["dist", k]["new"], total[k]] for k in ("app", "new")]), "",
          (f"**Result: the new cutoff wins ({total['new']} against {total['app']}). `CUTOFF[\"first\"][\"megaloc\"]` in `rewalk/match.py` changes from {APP} to {cut['dist']['new']}, in a separate commit.**"
           if win == "new" else f"**Result: {APP} stays ({total['app']} against {total['new']} for the new cutoff" + (", a tie" if total["app"] == total["new"] else "") + "). `rewalk/match.py` is not changed.**"), ""]
    for g in ("dist", "meridian"):
        hit = sorted((q for q in negs if q[g][1] >= min(cut[g].values())), key=lambda q: -q[g][1])
        s += [f"## Negatives that get matched, {GALS[g]} ({len(hit)} of {len(negs)}; any of the three cutoffs)", ""]
        s += [f"- {q['role']} `{q['path'].parent.name}/{q['path'].name}`: score {q[g][1]:.4f}, #1 `{q[g][0]}`, matched at {which(q, g)}" for q in hit] or ["- none"]
        s += [""]
    s += [f"Contact sheet of the distractor gallery's {len(hits)} (negative on the left, its #1 on the right): `matched_negatives.png`." if sheet else "No negative is matched, so there is no contact sheet.", "",
          "## Caveats", "",
          "- The test photos are AI-edited copies of 26 report photos; the cutoffs and the scored photos share scenes (the cutoff is set on set_1).",
          "- A negative is only \"no match\" if its right answer is not in the gallery: with the own report out, a negative can still find the same element in another report, or the same building. These count as wrong matches by the rule.",
          "- The new negatives are random photos of the 8 reports and include non-photos such as key maps, as in Test 1.",
          "- The same picture can be in two reports. Negatives that are the same picture as another negative (hash, or 32x24 correlation above 0.95) and that involve a new one: "
          + ("; ".join(f"`{a}` and `{b}`" for a, b in dup) if dup else "none") + ". The rule picks by path, so they stay in; a repeated picture counts twice."]
    s += [""]
    (OUT / "summary.md").write_text("\n".join(s), encoding="utf-8")
    print("Wrote", OUT)


def contact_sheet(items, path, w=220, h=165, pad=6, cap=30, cols=2):
    """items: (caption, caption 2, negative image, its #1 image). Pairs side by side, two pairs per row."""
    cw, ch = 2 * w + 3 * pad, h + cap + 2 * pad
    sheet = Image.new("RGB", (cols * cw, -(-len(items) // cols) * ch), "white")
    d = ImageDraw.Draw(sheet)
    for n, (c1, c2, a, b) in enumerate(items):
        x0, y0 = n % cols * cw, n // cols * ch
        for k, im in enumerate((a, b)):
            t = im.copy()
            t.thumbnail((w, h))
            sheet.paste(t, (x0 + pad + k * (w + pad), y0 + pad))
        d.text((x0 + pad, y0 + h + pad + 3), c1[:75], fill="black")
        d.text((x0 + pad, y0 + h + pad + 15), c2[:75], fill="black")
    sheet.save(path)


if __name__ == "__main__":
    main()
