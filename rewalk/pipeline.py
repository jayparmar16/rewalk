"""The whole run: read the report, read the photos, match, pick the newest, get verdicts, write the report."""
import json
import shutil
import time
from datetime import datetime
from pathlib import Path

from PIL import Image

from . import llm, match, pdf, photos, verdict, web_report

# $ per 1M tokens, gpt-6-luna. ponytail: a local model costs 0, so these follow the deployment in .env; change them with it.
PRICE_IN, PRICE_OUT = 0.10, 0.50


def flags(score, v, picker, embedder):
    """Short reasons a person should look at this replaced photo. No verdict (verdicts off) is not a reason: nothing was asked."""
    out = []
    cut = match.CUTOFF["first"].get(embedder)
    if picker == "first" and cut and score < 1.5 * cut:
        out.append("match score is close to the cutoff")
    if picker == "lightglue" and score < 2 * match.CUTOFF["lightglue"]:
        out.append("few matched points")  # the vlm picker has no score to judge
    if v and "error" in v:
        out.append("verdict failed")
    elif v:
        if v["same_item"] != "yes":
            out.append(f"AI is not sure it is the same item ({v['same_item']})")
        if v["verdict"] == "same":
            out.append("AI says same (repairs are often missed)")
    return out


def run(pdf_path, photos_dir, out_dir=None, **kw):
    """Run everything; if this call made out_dir and the run fails, the folder is removed again (so no empty runs/ folders).
    Arguments: see _run.
    """
    out = Path(out_dir or Path("runs") / datetime.now().strftime("%Y-%m-%d_%H%M%S"))
    made = not out.exists()
    try:
        return _run(pdf_path, photos_dir, out, **kw)
    except BaseException:
        if made:
            shutil.rmtree(out, ignore_errors=True)
        raise


def _run(pdf_path, photos_dir, out, *, report_date=None, embedder="megaloc", picker="first",
         ask=None, progress=print, verdicts=True, near_dup=True):
    """Run everything; writes out_dir/results.json and out_dir/report.html and returns the results dict.

    embedder: "clip", "dinov2", "megaloc", or a function(list of PIL images) -> unit vectors (for tests).
    ask: the VLM function ask(prompt, images, schema) -> dict. Defaults to the Azure one.
    progress: called with a short text message at each step.
    near_dup: False reads the report the old way (exact merge only); Test 1 and Test 2 use that. See pdf.read_report.
    """
    start = time.time()
    pdf_path, photos_dir = Path(pdf_path), Path(photos_dir)
    out.mkdir(parents=True, exist_ok=True)
    ask = ask or llm.ask_json
    embed = match.EMBEDDERS[embedder] if isinstance(embedder, str) else embedder
    name = embedder if isinstance(embedder, str) else getattr(embedder, "__name__", "custom")

    usage = {"calls": 0, "tokens_in": 0, "tokens_out": 0, "seconds": 0.0}

    def count(u):  # u: {tokens_in, tokens_out, seconds} from llm.ask_json, or None
        if u:
            usage["calls"] += 1
            for k in ("tokens_in", "tokens_out", "seconds"):
                usage[k] += u[k]

    def counted(prompt, images, schema):  # the VLM picker's calls; the verdicts carry their own usage
        answer = ask(prompt, images, schema)
        count(answer.get("_usage") if isinstance(answer, dict) else None)
        return answer

    progress("Reading the report")
    (out / "inputs").mkdir(exist_ok=True)
    if pdf_path.resolve() != (out / "inputs" / "report.pdf").resolve():  # the web app saves uploads straight there
        shutil.copy(pdf_path, out / "inputs" / "report.pdf")
    report = pdf.read_report(pdf_path, out, report_date, near_dup)
    progress(f"Report dated {report['date']}: {len(report['photos'])} photos on {report['n_pages']} pages")

    progress("Reading the new photos")
    usable, aside = photos.read_photos(photos_dir, report["date"])
    if photos_dir.resolve() != (out / "inputs" / "photos").resolve():
        shutil.copytree(photos_dir, out / "inputs" / "photos", dirs_exist_ok=True)
    (out / "photos").mkdir(exist_ok=True)
    images = {}
    for i, p in enumerate(usable + aside):  # a small JPEG of each, for the web report (browsers can't show HEIC)
        if p.get("reason") == "can't read":
            p["image"] = None  # nothing to show
            continue
        images[p["name"]] = im = photos.load_image(p["path"])
        p["image"] = f"photos/{i:04d}.jpg"
        small = im.copy()
        small.thumbnail((1600, 1600))
        small.save(out / p["image"], quality=88)
    progress(f"{len(usable)} usable photos, {len(aside)} set aside")

    matches, no_match = [], []
    if usable and report["photos"]:
        progress(f"Matching with {name} + {picker}")
        old_images = [Image.open(out / p["path"]).convert("RGB") for p in report["photos"]]
        found = match.match(old_images, [images[p["name"]] for p in usable], embed, picker, counted, name)
        for p, f in zip(usable, found):
            top = [{"id": report["photos"][j]["id"], "score": s} for j, s in zip(f["top"], f["top_scores"])]  # the 5 candidates
            if f["report"] is None:
                no_match.append({"name": p["name"], "image": p["image"], "score": f["score"], "top": top})
            else:
                matches.append({"name": p["name"], "image": p["image"], "date": p["date"], "path": p["path"], "top": top,
                                "report": f["report"], "report_photo": report["photos"][f["report"]]["id"], "score": f["score"]})
    else:  # a report with no photos (e.g. a scanned PDF): nothing to match against
        no_match = [{"name": p["name"], "image": p["image"], "score": 0.0, "top": []} for p in usable]
    winners, losers = match.newest_wins(matches)

    replaced = []
    for n, (j, m) in enumerate(sorted(winners.items()), 1):
        old = report["photos"][j]
        v = None
        if verdicts:
            progress(f"Verdict {n}/{len(winners)}: {old['id']}")
            try:
                v = verdict.get_verdict(ask, Image.open(out / old["path"]).convert("RGB"), images[m["name"]], old["text"])
                count(v["usage"])
            except Exception as err:  # keep going; one bad answer shouldn't lose the whole run
                v = {"error": str(err)}
        replaced.append({"report_photo": old["id"], "name": m["name"], "image": m["image"], "date": m["date"], "score": m["score"],
                         "verdict": v, "top": m["top"], "flags": flags(m["score"], v, picker, name)})

    results = {
        "created": datetime.now().isoformat(timespec="seconds"), "pdf": pdf_path.name, "report_date": report["date"],
        "settings": {"embedder": name, "picker": picker, "verdicts": verdicts},
        "report": {k: report[k] for k in ("n_pages", "photos", "logos_dropped", "merged")},
        "pages": {str(k): v for k, v in report["pages"].items()},
        "page_sizes": {str(k): v for k, v in report["page_sizes"].items()},
        "replaced": replaced,
        "set_aside": [{k: p[k] for k in ("name", "image", "date", "reason")} for p in aside],
        "no_match": no_match,
        "newer_found": [{"name": m["name"], "image": m["image"], "report_photo": m["report_photo"], "score": m["score"], "top": m["top"]}
                        for m in losers],
        "no_new_photo": [p["id"] for j, p in enumerate(report["photos"]) if j not in winners],
        "usage": {**usage, "seconds": round(usage["seconds"], 1), "run_seconds": round(time.time() - start),
                  "dollars": round((usage["tokens_in"] * PRICE_IN + usage["tokens_out"] * PRICE_OUT) / 1e6, 4)},
    }
    (out / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    web_report.write_report(results, out / "report.html")
    progress(f"Done: {out / 'report.html'}")
    return results
