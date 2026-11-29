"""Writes notebooks/make_ai_edits.ipynb from the cell sources below.

Run from the project root:  python scripts/build_ai_edits_notebook.py .
"""
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

root = Path(sys.argv[1])
cells = []
md = lambda s: cells.append(new_markdown_cell(s.strip()))
code = lambda s: cells.append(new_code_cell(s.strip()))

md(r"""
# Make AI-edited test photos

This takes one photo of each of the 26 items in the Meridian report and asks an image-editing model for **the same three edits of every photo**:

| Edit | Answer | What the AI is asked to do |
|---|---|---|
| Same | same | Reproduce the photo exactly; change nothing about the item. |
| Worse | worse | Make the item clearly more deteriorated, with damage that suits it. |
| Repaired | repaired | Show the item after maintenance work. Damage is fixed, or, if the item already looks fine, it's cleaned, repainted or replaced. |

In all three the camera position, framing and light stay exactly as in the report photo, so the item's condition is the only thing that differs. That's 78 edits, plus 4 photos of another school given the Same edit, whose right answer is "no match". The answers go in the answer key that Test 1 and Test 2 are scored against.

**What it writes, in `data/test_set/`**

- `set_1/`, `set_2/`, `set_3/`: the edited photos, with random file names. Each set has exactly one edit of every report photo, with a near-even mix of answers. The tool keeps only the newest photo for each report photo, so run it on one set at a time.
- `answer_key.csv`: for each photo, the report photo it belongs to (or `none`), any other report photo that's the same picture (`also_matches`), the expected answer, and the prompt.

**Rules from `plan.md` that it follows**

- Faces and plates are blurred before anything goes to an AI service (step 4).
- "Same" photos also get a no-change AI edit, so every photo has the AI look.
- File names don't give away the answer.
- Every photo is tagged "AI-edited" in its metadata. The report photos carry no date, so each copy is given `STAMP_DATE`, which is after the report.

**How to run it**

1. Put your keys in a `.env` file in the project folder. For Azure, that's `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_IMAGE_DEPLOYMENT`. For OpenAI, it's `OPENAI_API_KEY`.
2. Run all cells. With no keys it does a **dry run** into `data/_dryrun_test_set/` with fake edits, so you can try the whole flow for free.
3. Running it again skips the edits it has already made, so a failed call costs nothing to retry.
""")

md("## 1. Settings")
code(r'''
import base64, csv, io, os, random, secrets
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from IPython.display import display
from PIL import ExifTags, Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()

def load_env(path):
    """Read KEY=VALUE lines from .env without overriding what's already set."""
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("'\""))

load_env(ROOT / ".env")

REPORT_ID = "meridian_2018"
# Report photos have no stored date, so copies get this one. It must be after the
# report date (2018-03-12) or the tool sets the photo aside. Nov 14 was photo day.
STAMP_DATE = "2026:11:14 12:00:00"

MODEL = os.environ.get("AZURE_OPENAI_IMAGE_DEPLOYMENT") or "gpt-image-2"  # on Azure, your deployment name
SIZE = "1536x1024"  # landscape; the result is cropped back to the photo's 4:3 shape
QUALITY = "medium"
INPUT_FIDELITY = "high"  # keeps the photo's own detail (cracks, stains); "low" tidies them away
WORKERS = 4         # edits made at the same time
EDITS = ["same", "worse", "repaired"]
N_SETS = len(EDITS)
SEED = 2026
''')

md(r"""
## 2. Choose the photos

One photo for each of the 26 items, picked by eye for a clear view of the item, and avoiding cars where the item has another photo.

The report sometimes reuses one picture for two items. `G2041-03_1` (new chain link fence) is the same picture as `B2011-02_2`, and it's the only photo of that item. The answer key's `also_matches` column records this, so a match to either copy counts as right.

The decoys are photos of another DC school that look like Meridian items (brick, steel doors, cracked concrete, chain link), which makes them hard to reject.
""")
code(r'''
SOURCES = [
    "B2011-01_5.jpeg",  # brick wall, original building (Poor): cracked brick over a window
    "B2011-02_3.jpeg",  # brick wall, new addition
    "B2011-03_2.jpeg",  # painted steel wall panels
    "B2013-01_2.jpeg",  # aluminum louver
    "B2021-01_1.jpeg",  # fixed windows
    "B2021-02_3.jpeg",  # operable windows, larger
    "B2021-03_1.jpeg",  # operable windows, smaller
    "B2022-01_2.jpeg",  # glass curtain wall
    "B2031-01_1.jpeg",  # glazed exterior door (main entrance)
    "B2031-02_1.jpeg",  # fully glazed exterior door
    "B2032-01_1.jpeg",  # steel doors
    "B3011-01_1.jpeg",  # slate roof
    "B3011-02_1.jpeg",  # modified bitumen roof
    "B3011-03_1.jpeg",  # EPDM roof
    "G2022-01_1.jpeg",  # asphalt paving (has parked cars: plates blurred in step 4)
    "G2031-01_1.jpeg",  # brick pavers
    "G2031-02_3.jpeg",  # concrete paving (Fair): cracked
    "G2033-01_1.jpeg",  # concrete ramp
    "G2041-01_1.jpeg",  # mechanical screening
    "G2041-02_1.jpeg",  # ornamental metal fence
    "G2041-03_1.jpeg",  # chain link fence, new (same picture as B2011-02_2)
    "G2041-04_1.jpeg",  # chain link fence, older (Poor)
    "G2042-01_1.jpeg",  # retaining wall, older (Fair)
    "G2042-02_1.jpeg",  # retaining wall, new
    "G2047-01_1.jpeg",  # play equipment
    "G2047-02_1.jpeg",  # safety surface
]
DECOYS = [
    "payne_2018/B2011-02_2.jpeg",  # brick wall
    "payne_2018/B2031-01_2.jpeg",  # steel doors
    "payne_2018/G2022-03_2.jpeg",  # cracked concrete
    "payne_2018/G2041-01_3.jpeg",  # chain link fence
]

items = {}
for row in csv.DictReader(open(ROOT / "data/items.csv")):
    for p in row["old_photos"].split(";"):
        if p:
            items[p] = row
codes = [items[f"data/old_photos/{REPORT_ID}/{n}"]["item_id"] for n in SOURCES]
all_items = [r["item_id"] for r in csv.DictReader(open(ROOT / "data/items.csv")) if r["report_id"] == REPORT_ID]
assert sorted(codes) == sorted(all_items), "Use exactly one photo for each item"

# Report photos that are the same picture as a chosen one (the report sometimes reuses a photo).
def look(path):
    a = np.asarray(Image.open(path).convert("L").resize((32, 24)), dtype=float)[:20]  # skip the date stamp
    return (a - a.mean()) / (a.std() + 1e-6)

report_photos = sorted((ROOT / "data/old_photos" / REPORT_ID).glob("*.jpeg"))
looks = {p.name: look(p) for p in report_photos}
ALSO = {n: [m for m in looks if m != n and float((looks[n] * looks[m]).mean()) > 0.98] for n in SOURCES}

for name in SOURCES:
    item = items[f"data/old_photos/{REPORT_ID}/{name}"]
    also = f"  (same picture as {', '.join(ALSO[name])})" if ALSO[name] else ""
    print(f"{name:18} {item['rating']:12} {item['description']}{also}")
''')

md(r"""
## 3. Write the edits

The same three prompts for every photo; only the item's name and the damage or repair wording change. Where the report notes damage, the wording follows its notes.
""")
code(r'''
KEEP_VIEW = "Keep the camera position, framing, light and everything not mentioned exactly as they are."
COMMON = ("It must look like an ordinary, realistic phone photo. Remove the small date text in the "
          "bottom-right corner. Do not add people, readable text or license plates.")

WORSE = {
    "B2011-01": "many more cracked and missing bricks, stair-step cracks through the mortar, and rust streaks running down from the window lintel",
    "B2011-02": "stair-step cracks in the mortar, several broken bricks and white efflorescence stains",
    "B2011-03": "peeling, blistered paint, rust streaks and one visibly dented panel",
    "B2013-01": "bent and missing louver blades, with rust staining running down the brick below",
    "B2021-01": "a cracked pane in the arched window, peeling paint on the window frames and gaps in the sealant",
    "B2021-02": "a cracked window pane, peeling paint on the frames and gaps in the caulking",
    "B2021-03": "a cracked window pane, a rotted frame with peeling paint and crumbling brick below the sill",
    "B2022-01": "a cracked glass panel, failed sealant hanging from the joints and dirty water streaks down the glass",
    "B2031-01": "cracked door glass and a weathered grey wood frame with peeling finish",
    "B2031-02": "cracked door glass and a weathered grey wood frame with peeling finish",
    "B2032-01": "rust along the bottom of the doors, a dent in one door and peeling paint",
    "B3011-01": "several missing and broken slate shingles exposing the underlayment, and moss on the roof",
    "B3011-02": "a blistered, split roof membrane with open seams and ponding water",
    "B3011-03": "a torn, wrinkled roof membrane with open seams, patches and ponding water",
    "G2022-01": "potholes, wide alligator cracking and faded, broken parking lines",
    "G2031-01": "sunken, uneven pavers, several broken ones and weeds growing between them",
    "G2031-02": "wide cracks, broken spalled pieces and a heaved slab edge",
    "G2033-01": "cracked and spalled concrete on the ramp and a rusted, bent handrail",
    "G2041-01": "bent and missing screen panels, with rust streaks running down the wall below",
    "G2041-02": "rusted, peeling pickets, one bent picket and a leaning section",
    "G2041-03": "torn, sagging chain link and a bent gate",
    "G2041-04": "torn, sagging chain link, a bent top rail and a leaning post",
    "G2042-01": "large cracks, spalled concrete with exposed rebar and white efflorescence stains",
    "G2042-02": "large cracks, spalled corners and white efflorescence stains",
    "G2047-01": "faded, peeling paint, a cracked slide and rust on the posts",
    "G2047-02": "torn, worn-through patches in the rubber surface and gaps at the seams",
}
REPAIRED = {
    "B2011-01": "the cracked bricks are replaced, the mortar joints freshly repointed and the window lintel cleaned and painted",
    "B2011-02": "the brick is cleaned and the mortar joints freshly repointed",
    "B2011-03": "the steel panels are freshly repainted and their joints resealed",
    "B2013-01": "the louver is replaced with a new one and the brick around it cleaned",
    "B2021-01": "the window frames are freshly repainted and the sealant around them renewed",
    "B2021-02": "the window frames are freshly repainted and the sealant around them renewed",
    "B2021-03": "the window is replaced with a new one and the brick below the sill repointed",
    "B2022-01": "the glass is cleaned and all the joints resealed with fresh sealant",
    "B2031-01": "the wood doors and frame are refinished with fresh varnish",
    "B2031-02": "the wood doors and frame are refinished with fresh varnish",
    "B2032-01": "the steel doors are freshly repainted",
    "B3011-01": "worn and broken slates are replaced with new slates and the flashing renewed",
    "B3011-02": "the roof is covered with a new, clean membrane",
    "B3011-03": "the roof is covered with a new, clean membrane",
    "G2022-01": "the asphalt is resurfaced smooth and black with fresh parking lines",
    "G2031-01": "the pavers are reset level and stained or broken ones replaced",
    "G2031-02": "the cracked slab is replaced with fresh, even concrete",
    "G2033-01": "the ramp concrete is resurfaced and the handrail repainted",
    "G2041-01": "the screening is repainted and looks new",
    "G2041-02": "the fence is freshly repainted",
    "G2041-03": "the chain link fence and gate are replaced with new ones",
    "G2041-04": "the old fence is replaced with a new, taut chain link fence on straight posts",
    "G2042-01": "the cracks are patched and the wall surface cleaned and resealed",
    "G2042-02": "the wall is cleaned and resealed",
    "G2047-01": "the play equipment is freshly repainted in bright colors",
    "G2047-02": "the rubber surface is replaced with a new, even surface",
}

def prompts_for(item):
    what = item["description"]
    code = item["item_id"].split("_", 2)[2]  # e.g. B2011-01
    return {
        "same": f"Reproduce this photo as faithfully as possible. Change nothing about the {what} or its condition. {KEEP_VIEW}",
        "worse": f"Make the {what} look clearly more deteriorated: {WORSE[code]}. The damage must be easy to see. {KEEP_VIEW}",
        "repaired": f"Show the {what} after maintenance work: {REPAIRED[code]}. The work must be easy to see. {KEEP_VIEW}",
    }

# Sets: each photo's three edits go one to a set, rotating so every set gets a near-even mix of answers.
rng = random.Random(SEED)
order = SOURCES[:]
rng.shuffle(order)
PLAN = []
for k, name in enumerate(order):
    rel = f"data/old_photos/{REPORT_ID}/{name}"
    item = items[rel]
    also = ";".join(f"data/old_photos/{REPORT_ID}/{m}" for m in ALSO[name])
    for j, (edit, prompt) in enumerate(prompts_for(item).items()):
        PLAN.append(dict(source=rel, report_photo=rel, also_matches=also, item_id=item["item_id"], edit=edit,
                         verdict=edit, prompt=f"{prompt} {COMMON}", set=(k + j) % N_SETS + 1))
for i, name in enumerate(DECOYS):
    PLAN.append(dict(source=f"data/old_photos/{name}", report_photo="none", also_matches="", item_id="", edit="same",
                     verdict="", prompt=f"Reproduce this photo as faithfully as possible. Change nothing. {KEEP_VIEW} {COMMON}",
                     set=i % N_SETS + 1))

print(len(PLAN), "edits:", dict(Counter(p["verdict"] or "no match" for p in PLAN)))
for s in range(1, N_SETS + 1):
    print(f"set_{s}:", dict(Counter(p["verdict"] or "no match" for p in PLAN if p["set"] == s)))
print("\nPrompts for the first photo:")
for p in PLAN[:3]:
    print(f"- {p['edit']:9} {p['prompt']}\n")
''')

md(r"""
## 4. Check what will be sent

These are the exact images that go to the AI service. If you see a face or a license plate, add a box for it to `BLUR_BOXES` and run this cell again. When the sheet is clean, set `CHECKED_FOR_FACES_AND_PLATES = True`. Step 6 won't send anything until you do.
""")
code(r'''
# Boxes to blur, in pixels of the original photo (x0, y0, x1, y1).
BLUR_BOXES = {
    # Parked cars: the red Volvo's front plate, and where the plates of the two cars behind it would be.
    "data/old_photos/meridian_2018/G2022-01_1.jpeg": [(120, 111, 150, 133), (86, 72, 116, 95), (54, 56, 80, 71)],
}
# Checked Nov 27 for the 30 photos above: no faces. G2022-01_1's plates are blurred by the boxes above;
# the other cars (G2031-01, G2041-01, G2042-01, G2047-01/02, decoy G2041-01_3) show no readable plate.
# Set back to False and check again if you change SOURCES or DECOYS.
CHECKED_FOR_FACES_AND_PLATES = True

def prepare(rel):
    im = ImageOps.exif_transpose(Image.open(ROOT / rel)).convert("RGB")
    for box in BLUR_BOXES.get(rel, []):
        im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(12)), box[:2])
    return im

def sheet(rows, w=260):
    """rows: lists of (image, label). Returns one image with a row per list."""
    h = round(w * 0.75) + 20
    out = Image.new("RGB", (max(len(r) for r in rows) * w, len(rows) * h), "white")
    draw = ImageDraw.Draw(out)
    for y, row in enumerate(rows):
        for x, (im, label) in enumerate(row):
            out.paste(ImageOps.contain(im, (w - 4, h - 22)), (x * w + 2, y * h + 20))
            draw.text((x * w + 4, y * h + 4), label, fill="black")
    return out

prepared = {rel: prepare(rel) for rel in dict.fromkeys(p["source"] for p in PLAN)}
tiles = [(im, rel.split("/", 2)[2]) for rel, im in prepared.items()]
display(sheet([tiles[i:i + 5] for i in range(0, len(tiles), 5)]))
''')

md(r"""
## 5. Connect to the image model

It uses Azure if `.env` has Azure keys, then OpenAI, and otherwise does a dry run. In a dry run it makes fake edits locally and writes them to a separate folder.
""")
code(r'''
from openai import OpenAI

if os.environ.get("AZURE_OPENAI_ENDPOINT") and os.environ.get("AZURE_OPENAI_API_KEY"):
    from urllib.parse import urlsplit
    # Keep only https://<resource>.<domain>, in case .env holds a full "Target URI" from the portal.
    url = urlsplit(os.environ["AZURE_OPENAI_ENDPOINT"])
    base_url = f"{url.scheme}://{url.netloc}/openai/v1/"
    client, BACKEND = OpenAI(base_url=base_url, api_key=os.environ["AZURE_OPENAI_API_KEY"], max_retries=5), f"azure:{MODEL}"
elif os.environ.get("OPENAI_API_KEY"):
    client, BACKEND = OpenAI(max_retries=5), f"openai:{MODEL}"
else:
    client, BACKEND = None, "dry-run"

DRY_RUN = client is None
OUT = ROOT / ("data/_dryrun_test_set" if DRY_RUN else "data/test_set")
KEY = OUT / "answer_key.csv"
print("Backend:", BACKEND, "| writing to", OUT.relative_to(ROOT))

def edit(im, prompt):
    if DRY_RUN:
        out = ImageOps.autocontrast(im.resize((im.width * 4, im.height * 4), Image.LANCZOS))
        ImageDraw.Draw(out).text((12, 12), "DRY RUN: " + prompt[:70], fill="yellow")
        return out
    buf = io.BytesIO()
    im.copy().save(buf, "PNG")
    resp = client.images.edit(model=MODEL, image=("photo.png", buf.getvalue(), "image/png"),
                              prompt=prompt, size=SIZE, quality=QUALITY, input_fidelity=INPUT_FIDELITY)
    out = Image.open(io.BytesIO(base64.b64decode(resp.data[0].b64_json))).convert("RGB")
    return ImageOps.fit(out, (round(out.height * im.width / im.height), out.height))  # back to the photo's shape

def source_date(rel):
    exif = Image.open(ROOT / rel).getexif()
    return exif.get_ifd(ExifTags.IFD.Exif).get(ExifTags.Base.DateTimeOriginal) or exif.get(ExifTags.Base.DateTime)

def save(im, path, date):
    exif = Image.Exif()
    exif[ExifTags.Base.ImageDescription] = "AI-edited image, not a real photo"
    exif[ExifTags.Base.Software] = f"Re-Walk test set ({BACKEND})"
    exif[ExifTags.Base.DateTime] = date
    sub = exif.get_ifd(ExifTags.IFD.Exif)
    sub[ExifTags.Base.DateTimeOriginal] = date
    sub[ExifTags.Base.DateTimeDigitized] = date
    im.save(path, "JPEG", quality=92, exif=exif)
''')

md(r"""
## 6. Make the edits

This is the only cell that costs money: one image edit per row of the plan, `WORKERS` at a time. Results are saved as they arrive, and running it again does only the ones still missing.
""")
code(r'''
FIELDS = ["photo", "set", "report_photo", "also_matches", "item_id", "expected_verdict", "edit", "source",
          "prompt", "model", "made_at", "checked", "notes"]
done = {(r["source"], r["edit"]) for r in csv.DictReader(open(KEY))} if KEY.exists() else set()
todo = [p for p in PLAN if (p["source"], p["edit"]) not in done]
print(f"{len(done)} already made, {len(todo)} to make with {BACKEND}")
assert DRY_RUN or CHECKED_FOR_FACES_AND_PLATES, "Check the sheet in step 4 first, then set CHECKED_FOR_FACES_AND_PLATES = True"

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "README.txt").write_text(
    "Every image in these folders is AI-edited. Some show made-up damage or repairs on a real school.\n"
    "Label them 'AI-edited' wherever they are shared. The answers are in answer_key.csv.\n")
new_key = not KEY.exists()
with open(KEY, "a", newline="") as f, ThreadPoolExecutor(WORKERS) as pool:
    writer = csv.DictWriter(f, FIELDS)
    if new_key:
        writer.writeheader()
    jobs = {pool.submit(edit, prepared[p["source"]], p["prompt"]): p for p in todo}
    for i, job in enumerate(as_completed(jobs), 1):
        p = jobs[job]
        try:
            out = job.result()
        except Exception as e:
            print(f"[{i}/{len(todo)}] FAILED {p['source']} {p['edit']}: {e}")
            continue
        photo = f"set_{p['set']}/{secrets.token_hex(4)}.jpg"
        (OUT / photo).parent.mkdir(exist_ok=True)
        save(out, OUT / photo, source_date(p["source"]) or STAMP_DATE)
        writer.writerow(dict(photo=photo, set=p["set"], report_photo=p["report_photo"], also_matches=p["also_matches"],
                             item_id=p["item_id"], expected_verdict=p["verdict"], edit=p["edit"], source=p["source"],
                             prompt=p["prompt"], model=BACKEND,
                             made_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), checked="", notes=""))
        f.flush()
        print(f"[{i}/{len(todo)}] {p['source'].split('/')[-1]:18} {p['edit']:9} -> {photo}")
''')

md(r"""
## 7. Review

There's one row per photo: the report photo first, then its edits. AI edits don't always do what they're asked. If one doesn't match its label (say, a **worse** edit with no damage you can see), mark it `reject`; otherwise mark it `ok`. The viewer in step 8 is the easiest place to do this. You can also type the mark straight into the `checked` column of `answer_key.csv`. To make a rejected edit again, delete its row and its file, then rerun step 6.
""")
code(r'''
key = list(csv.DictReader(open(KEY))) if KEY.exists() else []
assert key, "No photos made yet: see the errors from step 6"
print(len(key), "photos |", dict(Counter(r["expected_verdict"] or "no match" for r in key)),
      "| per set:", dict(sorted(Counter(r["set"] for r in key).items())))
rows = []
for rel in dict.fromkeys(p["source"] for p in PLAN):
    made = sorted([r for r in key if r["source"] == rel], key=lambda r: EDITS.index(r["edit"]))
    if made:
        rows.append([(prepared[rel], "report photo" if made[0]["report_photo"] != "none" else "decoy (no match)")] +
                    [(Image.open(OUT / r["photo"]), f"{r['edit']}  {r['photo']}") for r in made])
display(sheet(rows))
''')

md(r"""
## 8. Open the viewer

This builds `index.html` next to the photos. Double-click it to see each report photo beside its edits. Click an edit to compare the two side by side or with a slider. You can mark each edit **ok** or **reject** there, then use **Download answer key** to save `answer_key.csv` with your marks filled in.
""")
code(r'''
import subprocess, sys
subprocess.run([sys.executable, "-I", str(ROOT / "scripts/build_viewer.py"), str(ROOT), str(OUT)], check=True)
print("Open:", OUT / "index.html")
''')

nb = new_notebook(cells=cells, metadata={
    "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
    "language_info": {"name": "python"},
})
out = root / "notebooks/make_ai_edits.ipynb"
out.parent.mkdir(exist_ok=True)
nbformat.write(nb, out)
print("wrote", out)
