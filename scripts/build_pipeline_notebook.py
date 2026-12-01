"""Writes notebooks/pipeline.ipynb. The code cells for each stage are the source of the rewalk modules,
copied in when this script runs, so the notebook starts in sync with the package.

Run from the project root:  uv run python scripts/build_pipeline_notebook.py .
"""
import inspect
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from rewalk import llm, match, pdf, photos, verdict, web_report  # noqa: E402

cells = []
md = lambda s: cells.append(new_markdown_cell(s.strip()))
code = lambda s: cells.append(new_code_cell(s.strip()))
module = lambda m: cells.append(new_code_cell(inspect.getsource(m).strip()))

md(r"""
# Re-Walk pipeline sandbox

Each stage of the tool as separate cells, to try things out. The stage cells hold a **copy** of the `rewalk/` module
source from when this notebook was built (`scripts/build_pipeline_notebook.py`), so edit them here freely;
nothing flows back into the package. The last cells run the real `rewalk.pipeline.run`.

Cells that call the VLM are marked **(API)**. Run everything else first; it needs no keys.
""")

md("## 0. Setup")
code(r'''
import sys
from pathlib import Path
from PIL import Image
from IPython.display import display

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))
__file__ = str(ROOT / "rewalk" / "llm.py")  # the pasted llm.load_env looks for .env next to the package
WORK = ROOT / "runs" / "notebook"          # scratch output of this notebook
PDF = ROOT / "data/reports/meridian_2018/report.pdf"
PHOTOS = ROOT / "data/test_set/set_1"

def grid(images, labels=None, w=220):
    """Show a row of PIL images."""
    out = Image.new("RGB", (len(images) * w, int(w * 0.8) + 4), "white")
    for i, im in enumerate(images):
        im = im.copy()
        im.thumbnail((w - 4, int(w * 0.8)))
        out.paste(im, (i * w + 2, 2))
    display(out)
''')

md("## 1. Read the report (`rewalk/pdf.py`)")
module(pdf)
code(r'''
report = read_report(PDF, WORK)
print(report["date"], "|", report["n_pages"], "pages |", len(report["photos"]), "photos |",
      report["logos_dropped"], "logos dropped |", report["merged"], "duplicates merged")
p = report["photos"][60]
print(p["id"], "pages", p["pages"], "|", len(p["source_sha256s"]), "copies merged | sha", p["source_sha256"][:12])
print(p["text"][:300])
grid([Image.open(WORK / q["path"]) for q in report["photos"][60:65]])
''')

md("## 2. Read the new photos and their dates (`rewalk/photos.py`)")
module(photos)
code(r'''
usable, aside = read_photos(PHOTOS, report["date"])
print(len(usable), "usable,", len(aside), "set aside")
print(usable[0])
grid([load_image(u["path"]) for u in usable[:5]])
''')

md("""
## 3. Match (`rewalk/match.py`)

Embedding retrieval, then a picker. Try `EMBEDDERS["clip"]`, `["dinov2"]` or `["megaloc"]`; change `picker` to
`"lightglue"` (local) or `"vlm"` **(API)**. Each embedder loads once and is freed afterwards.
""")
module(match)
code(r'''
old_images = [Image.open(WORK / q["path"]).convert("RGB") for q in report["photos"]]
new_images = [load_image(u["path"]) for u in usable]
found = match(old_images, new_images, EMBEDDERS["megaloc"], picker="first", embedder_name="megaloc")
for u, f in list(zip(usable, found))[:3]:
    print(u["name"], "->", f["report"] and report["photos"][f["report"]]["id"], round(f["score"], 3))
    grid([load_image(u["path"])] + [old_images[j] for j in f["top"]])  # the new photo, then its top 5
''')
code(r'''
# Newest wins. Dates are all the same in the test sets, so ties go to the higher score.
rows = [{"name": u["name"], "date": u["date"], "report": f["report"], "score": f["score"]}
        for u, f in zip(usable, found) if f["report"] is not None]
winners, losers = newest_wins(rows)
print(len(winners), "report photos replaced;", len(losers), "newer photo found;", len(found) - len(rows), "no match")
''')

md("## 4. The VLM call and the verdict **(API)** (`rewalk/llm.py`, `rewalk/verdict.py`)")
module(llm)
module(verdict)
code(r'''
# Compare one old photo with its replacement. Costs one VLM call.
j, m = next(iter(winners.items()))
old = old_images[j]
new = load_image(next(u["path"] for u in usable if u["name"] == m["name"]))
grid([old, new])
get_verdict(ask_json, old, new, report["photos"][j]["text"])
''')

md("## 5. The web report (`rewalk/web_report.py`)")
module(web_report)

md("""
## 6. The whole pipeline

`rewalk.pipeline.run` does steps 1 to 5 and saves everything under `runs/`. This first cell skips the verdicts
(`verdicts=False`), so it uses no API.
""")
code(r'''
from rewalk.pipeline import run
results = run(PDF, PHOTOS, WORK / "run_no_verdict", embedder="megaloc", picker="first", verdicts=False)
print(len(results["replaced"]), "replaced |", len(results["no_match"]), "no match |", len(results["newer_found"]), "newer found")
''')
code(r'''
# (API) The same run with verdicts: about one VLM call per replaced photo.
# results = run(PDF, PHOTOS, WORK / "run_with_verdict", embedder="megaloc", picker="first")
''')

nb = new_notebook(cells=cells, metadata={
    "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
    "language_info": {"name": "python"},
})
out = root / "notebooks/pipeline.ipynb"
out.parent.mkdir(exist_ok=True)
nbformat.write(nb, out)
print("wrote", out)
