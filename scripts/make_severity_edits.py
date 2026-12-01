#!/usr/bin/env python3
"""Make the severity photo set: one minor and one moderate AI edit of each of the 26 v2 report photos.

Output in data/test_set_severity/:
  minor/set_1/, moderate/set_1/   26 photos each, one per report photo
  answer_key.csv                  v2's columns plus severity, input_tokens and output_tokens
Plan: "Severity photo set" in plan.md. Same model and settings as v2 (gpt-image-1.5, high input fidelity,
medium quality, 1536x1024 cropped back to 4:3); no blur, no camera move. Rerunning skips photos already made.

    uv run python scripts/make_severity_edits.py              dry run (default): no network, placeholders in a temp folder
    uv run python scripts/make_severity_edits.py --only 5     5 per step (dry run unless --go)
    uv run python scripts/make_severity_edits.py --go         PAID: calls the image API

Dallas set (--set dallas): 25 report photos x 5 categories (same, minor, moderate, severe, repaired), read from
data/test_set_dallas/prompts.csv (or --prompts <csv>); each prompt is sent verbatim. Output in data/test_set_dallas/:
<category>/<hex>.jpg and answer_key.csv. --only N = the first N ids in prompts.csv x all their categories.

    uv run python scripts/make_severity_edits.py --set dallas                dry run
    uv run python scripts/make_severity_edits.py --set dallas --only 5 --go  PAID: 25 images
    uv run python scripts/make_severity_edits.py --set dallas --go           PAID: all 125 (made ones are skipped)
"""
import argparse
import base64
import csv
import io
import json
import os
import secrets
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from openai import OpenAI
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from make_capture_variations import load_env, save  # save() stamps the "AI-edited" EXIF and the date

ROOT = Path(__file__).resolve().parent.parent
SIZE, QUALITY, INPUT_FIDELITY = "1536x1024", "medium", "high"  # as v2
KEEP_VIEW = "Keep the camera position, framing, light and everything not mentioned exactly as they are."  # as v2
COMMON = ("It must look like an ordinary, realistic phone photo. Remove the small date text in the "
          "bottom-right corner. Do not add people, readable text or license plates.")  # as v2
# Boxes to blur, in pixels of the original photo (x0, y0, x1, y1): the parked cars' plates (as v2).
BLUR_BOXES = {
    "data/old_photos/meridian_2018/G2022-01_1.jpeg": [(120, 111, 150, 133), (86, 72, 116, 95), (54, 56, 80, 71)],
}
STEPS = {  # severity -> (the "what", the size sentence)
    "minor": ("one small, early sign of wear",
              "Keep it small: it should cover only a small part of the photo and be noticed only when you look "
              "closely, not at a glance."),
    "moderate": ("some clear damage",
                 "It should be clearly visible, but limited to part of the {item}; not heavy or widespread damage."),
}
FIELDS = ["photo", "severity", "set", "report_photo", "also_matches", "item_id", "expected_verdict", "edit", "source",
          "prompt", "model", "input_tokens", "output_tokens", "made_at", "checked", "notes"]

DALLAS_FIELDS = ["photo", "set", "report_photo", "source", "item_id", "category", "expected_verdict", "severity",
                 "deficiency_short", "wording", "prompt", "model", "input_tokens", "output_tokens", "made_at", "checked", "notes"]
VERDICT = {"same": "same", "minor": "worse", "moderate": "worse", "severe": "worse", "repaired": "repaired"}

MINOR = {
    "B2011-01": "a hairline crack through one brick",
    "B2011-02": "a small patch of faint white efflorescence on a few bricks near the bottom of the wall",
    "B2011-03": "one tiny rust spot at the edge of a panel",
    "B2013-01": "one slightly bent louver blade",
    "B2021-01": "a small patch of chipped paint on one window frame",
    "B2021-02": "a short stretch of cracked, dried-out caulking at the edge of one window",
    "B2021-03": "a few small flakes of peeling paint on the frame of one window",
    "B2022-01": "a few faint dirt streaks on the glass below one joint",
    "B2031-01": "slightly worn varnish at one corner of the wood frame",
    "B2031-02": "slightly worn varnish on the wood frame around the door handle",
    "B2032-01": "a few small paint chips along the bottom edge of one door",
    "B3011-01": "one slate with a small crack",
    "B3011-02": "one small blister in the membrane",
    "B3011-03": "a few small wrinkles along one seam of the membrane",
    "G2022-01": "one thin crack in the asphalt",
    "G2031-01": "a few small weeds in the joints between two or three pavers",
    "G2031-02": "a thin hairline crack at one joint",
    "G2033-01": "light rust at the base of one handrail post",
    "G2041-01": "one slightly bent screen panel",
    "G2041-02": "a few small rust spots on two or three pickets",
    "G2041-03": "a few small rust spots on the top rail",
    "G2041-04": "one small tear at the bottom of the mesh",
    "G2042-01": "one thin crack",
    "G2042-02": "one thin hairline crack",
    "G2047-01": "a few small spots of chipped paint on one post",
    "G2047-02": "a few small worn spots in the surface",
}
MODERATE = {
    "B2011-01": "a few cracked bricks, some open mortar joints beside the window and rust staining along the lintel",
    "B2011-02": "a stair-step crack in the mortar across one section of the wall, with a patch of white efflorescence",
    "B2011-03": "a patch of peeling, blistered paint with rust streaks on a few panels",
    "B2013-01": "a few bent louver blades and a rust-brown stain running down the brick below",
    "B2021-01": "peeling paint along one window frame and a gap in the sealant at one corner",
    "B2021-02": "peeling paint on the frame of one window and a long gap in the caulking along its sill",
    "B2021-03": "peeling paint and darkened, soft-looking wood on the frame of one window, with a few crumbling mortar joints below the sill",
    "B2022-01": "sealant peeling away from several joints and dirty water streaks down a few panels",
    "B2031-01": "peeling varnish and greying wood along the lower part of the door frame",
    "B2031-02": "peeling varnish and a grey, weathered patch on the lower part of the frame, with scuffing around the handle",
    "B2032-01": "rust and peeling paint along the bottom of one door, and a small dent in it",
    "B3011-01": "three or four missing slates in one area of the roof, showing the dark underlayment",
    "B3011-02": "several blisters and a split along one seam, with a small area of standing water",
    "B3011-03": "a lifted, open seam along part of the roof, a few wrinkles and a small puddle",
    "G2022-01": "a patch of alligator cracking in one area, a small pothole and faded parking lines",
    "G2031-01": "a few sunken, uneven pavers in one area, one broken paver and weeds in the joints",
    "G2031-02": "a wider crack across one slab, a few chipped pieces at the joint and a slightly raised slab edge",
    "G2033-01": "a cracked section of the ramp with a small spalled patch, and rust on part of the handrail",
    "G2041-01": "a couple of bent panels and a visible rust streak running down the wall below",
    "G2041-02": "rust and peeling paint on many pickets in one section, and one slightly bent picket",
    "G2041-03": "a short tear in the mesh, a sagging section between two posts and rust on the top rail",
    "G2041-04": "a sagging section of mesh with a few torn spots, and one post leaning slightly",
    "G2042-01": "a few cracks, a small chipped-out area and white efflorescence stains on one section of the wall",
    "G2042-02": "a long crack, a small chipped corner and a patch of white efflorescence",
    "G2047-01": "faded, peeling paint on one section and rust on a couple of posts",
    "G2047-02": "a worn patch where the surface is thin and torn, and a gap opening along one seam",
}
DEFECTS = {"minor": MINOR, "moderate": MODERATE}


def prompt_for(severity, item, code):
    what, size = STEPS[severity]
    return (f"Add {what} to the {item}: {DEFECTS[severity][code]}. {size.format(item=item)} Change nothing else. "
            f"{KEEP_VIEW} {COMMON}")


def build_plan(root, only=None):
    """One row per (report photo, severity): the 26 v2 'same' rows' sources, so report_photo/also_matches match v2."""
    v2 = [r for r in csv.DictReader(open(root / "data/test_set/answer_key.csv", encoding="utf-8"))
          if r["edit"] == "same" and r["report_photo"] != "none"]
    items = {r["item_id"]: r for r in csv.DictReader(open(root / "data/items.csv", encoding="utf-8"))}
    v2.sort(key=lambda r: r["item_id"])
    if only:  # an even spread over the items, the same ones in both steps
        v2 = v2[::max(1, len(v2) // only)][:only]
    plan = [dict(severity=sev, source=r["source"], report_photo=r["report_photo"], also_matches=r["also_matches"],
                 item_id=r["item_id"], prompt=prompt_for(sev, items[r["item_id"]]["description"], r["item_id"].split("_", 2)[2]))
            for sev in STEPS for r in v2]
    for p in plan:
        p.update(key=(p["source"], p["severity"]), folder=f"{p['severity']}/set_1", size=SIZE,
                 blur=BLUR_BOXES.get(p["source"], []),
                 row=dict(severity=p["severity"], set=1, report_photo=p["report_photo"], also_matches=p["also_matches"],
                          item_id=p["item_id"], expected_verdict="worse", edit=f"worse_{p['severity']}", source=p["source"],
                          prompt=p["prompt"]))
    return plan


def build_dallas_plan(root, prompts, only=None):
    """One row per prompts.csv row, in file order; --only N keeps the first N ids with all their categories."""
    rows = list(csv.DictReader(open(prompts, encoding="utf-8")))
    ids = list(dict.fromkeys(r["id"] for r in rows))[:only]
    plan = []
    for r in rows:
        if r["id"] not in ids:
            continue
        src = r["source"] or f"data/old_photos/dallas_2026/{r['id']}.jpeg"
        cat = r["category"]
        plan.append(dict(
            key=(r["id"], cat), source=src, prompt=r["prompt"], folder=cat, size=r["size"],
            blur=[tuple(b) for b in json.loads(r["blur_boxes"] or "[]")],
            row=dict(set=cat, report_photo=r["id"], source=src, item_id=f"dallas_2026_{r['id']}", category=cat,
                     expected_verdict=VERDICT[cat], severity=cat if cat in ("minor", "moderate", "severe") else "",
                     deficiency_short=r["deficiency_short"], wording=r["wording"], prompt=r["prompt"])))
    return plan


def prepare(root, rel, boxes=()):
    im = ImageOps.exif_transpose(Image.open(root / rel)).convert("RGB")
    for box in boxes:
        im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(12)), box[:2])
    return im


def edit(client, model, im, prompt, size=SIZE):
    """Returns (image, usage). With no client (dry run): a placeholder like the notebook's, no network."""
    if client is None:
        out = ImageOps.autocontrast(im.resize((im.width * 4, im.height * 4), Image.LANCZOS))
        ImageDraw.Draw(out).text((12, 12), "DRY RUN: " + prompt[:70], fill="yellow")
        return out, None
    buf = io.BytesIO()
    im.save(buf, "PNG")
    resp = client.images.edit(model=model, image=("photo.png", buf.getvalue(), "image/png"), prompt=prompt,
                              size=size, quality=QUALITY, input_fidelity=INPUT_FIDELITY)
    out = Image.open(io.BytesIO(base64.b64decode(resp.data[0].b64_json))).convert("RGB")
    return ImageOps.fit(out, (round(out.height * im.width / im.height), out.height)), resp.usage


def run(root, out_dir, client=None, model="dry-run", only=None, prompts=None):
    """prompts=None: the Meridian minor/moderate set; prompts=<csv>: the Dallas set."""
    key_path = out_dir / "answer_key.csv"
    fields = DALLAS_FIELDS if prompts else FIELDS
    keycols = ("report_photo", "category") if prompts else ("source", "severity")
    done = {tuple(r[c] for c in keycols) for r in csv.DictReader(open(key_path, encoding="utf-8"))} if key_path.exists() else set()
    plan = build_dallas_plan(root, prompts, only) if prompts else build_plan(root, only)
    todo = [p for p in plan if p["key"] not in done]
    print(f"{len(plan)} planned, {len(done)} already made, {len(todo)} to make ({'azure:' + model if client else 'DRY RUN'}) in {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)
    if not prompts:
        (out_dir / "README.txt").write_text(
            "Every image here is AI-edited. They show made-up damage on a real school (minor and moderate).\n"
            "Label them 'AI-edited' wherever they are shared. Answers: answer_key.csv.\n")
    prepared = {}
    for p in todo:  # one blurred copy per (photo, boxes)
        prepared.setdefault((p["source"], tuple(p["blur"])), prepare(root, p["source"], p["blur"]))
    new_key = not key_path.exists()
    with open(key_path, "a", newline="", encoding="utf-8") as f, ThreadPoolExecutor(4) as pool:
        writer = csv.DictWriter(f, fields)
        if new_key:
            writer.writeheader()
        jobs = {pool.submit(edit, client, model, prepared[(p["source"], tuple(p["blur"]))], p["prompt"], p["size"]): p for p in todo}
        for n, job in enumerate(as_completed(jobs), 1):
            p = jobs[job]
            try:
                im, usage = job.result()
            except Exception as e:
                print(f"[{n}/{len(todo)}] FAILED {p['source']} {p['key'][1]}: {e}")
                continue
            photo = f"{p['folder']}/{secrets.token_hex(4)}.jpg"
            (out_dir / photo).parent.mkdir(parents=True, exist_ok=True)
            save(im, out_dir / photo, f"Re-Walk {'Dallas' if prompts else 'severity'} set ({'azure:' + model if client else 'dry-run'})")
            writer.writerow(dict(
                p["row"], photo=photo, model=f"azure:{model}" if client else "dry-run",
                input_tokens=usage.input_tokens if usage else "", output_tokens=usage.output_tokens if usage else "",
                made_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), checked="", notes=""))
            f.flush()
            print(f"[{n}/{len(todo)}] {p['source'].split('/')[-1]:18} {p['key'][1]:9} -> {photo}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="the default: no network, placeholders in a temp folder")
    ap.add_argument("--go", action="store_true", help="PAID: really call the image API (writes to data/test_set_severity)")
    ap.add_argument("--only", type=int, metavar="N", help="make just N per step (an even spread of items)")
    ap.add_argument("--out", type=Path, help="output folder (default: data/test_set_severity or data/test_set_dallas, or a temp folder in a dry run)")
    ap.add_argument("--set", choices=["meridian", "dallas"], default="meridian", help="which set (default meridian)")
    ap.add_argument("--prompts", type=Path, help="Dallas prompts.csv (default: data/test_set_dallas/prompts.csv); implies --set dallas")
    args = ap.parse_args(argv)
    dallas = args.set == "dallas" or args.prompts is not None
    prompts = (args.prompts or ROOT / "data/test_set_dallas/prompts.csv") if dallas else None
    if args.go and args.dry_run:
        ap.error("--go and --dry-run cannot be used together")
    if not args.go:
        out = (args.out or Path(tempfile.gettempdir()) / ("rewalk_dallas_dryrun" if dallas else "rewalk_severity_dryrun")).resolve()
        assert (ROOT / "data") not in out.parents, "a dry run must not write into data/"
        return run(ROOT, out, None, only=args.only, prompts=prompts)
    load_env(ROOT / ".env")
    url = urlsplit(os.environ["AZURE_OPENAI_ENDPOINT"])  # keep only https://<resource>.<domain>
    client = OpenAI(base_url=f"{url.scheme}://{url.netloc}/openai/v1/", api_key=os.environ["AZURE_OPENAI_API_KEY"], max_retries=5)
    run(ROOT, args.out or ROOT / ("data/test_set_dallas" if dallas else "data/test_set_severity"), client,
        os.environ["AZURE_OPENAI_IMAGE_DEPLOYMENT"], args.only, prompts)


if __name__ == "__main__":
    main()
