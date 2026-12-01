# Re-Walk

Re-Walk brings the photos in a Property Condition Assessment (PCA) report up to date.

You give it one PCA report (PDF) and a folder of new property photos. It finds which new photo shows the same thing as each report photo, keeps the most recent one, and says whether the item looks **same, worse, repaired, or can't tell**. It then writes a web report with the PDF page, the old image, the new image and the verdict.

The plan, the test design and the decisions so far are in `plan.md`.

## Setup

Tested on Windows 11. You need [uv](https://docs.astral.sh/uv/) and git. Python 3.12 or 3.13 is used (PyTorch has no wheels for 3.15 yet).

```
uv sync
```

Then create a `.env` file in the project root. The verdict step needs these keys (values are never printed or saved):

- `AZURE_OPENAI_CHAT_ENDPOINT`
- `AZURE_OPENAI_CHAT_API_KEY`
- `AZURE_OPENAI_CHAT_DEPLOYMENT`

The scripts that make the test photos also use `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_IMAGE_DEPLOYMENT`. The tool itself doesn't.

**CUDA note.** `pyproject.toml` pulls PyTorch from the CUDA 12.8 wheel index (`pytorch-cu128`), which works on an RTX 3080. With no GPU the tool still runs, on the CPU, but slower. The first run downloads the CLIP and DINOv2 weights from Hugging Face. MegaLoc and LightGlue's DISK weights download from GitHub the first time they are used. `lightglue` is installed from GitHub, so git must be on your PATH.

## Run it

```
uv run python -m rewalk <report.pdf> <photos_folder> [options]
```

| Flag | What it does |
|---|---|
| `--report-date YYYY-MM-DD` | Use this as the report date. Without it, the date comes from the PDF's creation date (then its modified date). If neither gives a date, the run stops with an error. |
| `--embedder clip\|dinov2\|megaloc` | The model that picks each new photo's top 5 report photos. Default `megaloc`, the best in Test 1. |
| `--picker first\|lightglue\|vlm` | How to choose from the top 5: take the first, check with LightGlue (DISK points), or ask the VLM. Default `first`. |
| `--no-verdict` | Skip the verdict step. No API calls are made (the `vlm` picker still calls the API). |
| `--out FOLDER` | Where to write the run. Default `runs/<date-time>`. |

Example:

```
uv run python -m rewalk data/reports/meridian_2018/report.pdf data/test_set/set_1
```

Photos can be JPEG, PNG or HEIC. A photo needs a stored date (EXIF). Photos with no date, or dated before the report, are set aside and listed in the report. So is a file that can't be opened as an image (for example a macOS `._x.jpg`, or a cut-off file): its reason is "can't read", and the report lists it with no picture.

A run that fails on the command line leaves no folder behind.

## How the report is read

`rewalk/pdf.py` takes every embedded image of the PDF and keeps the real photos:

- An image needs at least 150 px on each side and must not be 1-bit (a mask). Smaller images (icons, bullets) and narrow portrait photos under 150 px wide are skipped. Lowering the limit to 100 px (with a longest side of at most 3 times the shortest) would add 37 real photos on the 11 test PDFs; it is not done yet (see `plan.md`).
- Byte-identical images merge, and so do near-duplicates: images whose 32x24 grayscale correlation is 0.99 or more (a PDF often shows one photo twice, recompressed). A merged photo keeps every page it is on and the text of all those pages; the image shown is the first copy's. On the Meridian PDF 453 images become 225 photos.
- A picture on 6 or more pages is a logo and is dropped (real photos were seen on up to 5 pages, logos on 7 or more).
- An image that is at least 60% pure white (a chart, table, label or plan) is dropped.

`results/reader_check.md` has the counts for each of the 11 PDFs in `data/reports`. `mpd5d_2021` has no embedded photos (its photo frames are empty), so it gives 0 photos.

## Web app

```
uv run python -m rewalk.app [--port 8000]
```

Then open http://127.0.0.1:8000. The app listens on localhost only, for one user, with no login. It answers only to the host names `127.0.0.1` and `localhost` (with the port it was started on), so a web page can't reach it through a DNS-rebinding trick; any other `Host` gets 403. `[::1]` is refused too, because the app listens on IPv4 only. It also refuses a request that comes from another web site (a foreign `Origin`, 403).

The home page has a form and a list of runs:

- Choose the report PDF and a photo folder (or some photo files), then the embedder, the picker, and whether to get verdicts. The report date is optional, as on the command line. Photo files that aren't JPEG, PNG or HEIC are skipped, and so are macOS `._*` files and `.DS_Store`. One upload can hold up to 5000 photos and 4 GB in all; a bigger one gets 413 ("too big") and leaves no run folder. Folder names are dropped and file names are cleaned; two files with the same name get `_2`, `_3`.
- The run starts in the background and the page shows its progress, one line per step. If you reload the page, it picks up the run that is going and shows its whole log again. Click any run in the list to see its log. Runs go one at a time: a second upload waits in the queue ("queued").
- The list shows every run in `runs/`, newest first, with its state (queued, running, done, failed), its counts and a link to `report.html`. Runs made on the command line are listed too. The list is read from disk, so it survives a restart.
- A failed run shows its error. If the app stops while a run is queued or running, that run shows as failed ("interrupted: the app stopped") the next time the app starts.

Each web run also saves `status.json` in its folder: the state, the options, the progress lines, the error if any, and the times. It is written through a temp file and swapped in, so a reader never sees half of it. It holds no keys. The API is `POST /api/runs`, `GET /api/runs` and `GET /api/runs/<id>`; the run folders are served at `/runs/<id>/`. The page is `rewalk/static/index.html`. It has drop areas for the PDF and the photos, a progress bar and a log that follows the newest line, a state badge on each run, light and dark themes, and it works on a phone-width screen.

## What a run saves

```
runs/<date-time>/
  inputs/report.pdf, inputs/photos/   copies of what you gave it
  report_photos/                      the report photos, as JPEG
  pages/                              the PDF pages that have photos, as PNG
  photos/                             a small JPEG of every new photo
  results.json                        everything the report shows
  status.json                         state and progress (web app runs only)
  report.html                         open this one
```

`report.html` shows summary counts, verdict filter buttons (they need JavaScript; without it every card shows) and one large card for each replaced report photo (PDF page or pages, old image, new image, verdict), worst first. It prints cleanly and links back to the runs list. Below that it lists set-aside photos, photos with no match, older photos beaten by a newer one, and report photos with no new photo. All paths in it are relative, so the folder can be moved.

## Tests and notebook

```
uv run pytest -q
```

The tests use a fake model and a small generated PDF. They need no keys and no GPU.

`notebooks/pipeline.ipynb` has each stage as separate cells, for trying things out. It holds a copy of the package code, so it may drift. To rebuild it from the package:

```
uv run python scripts/build_pipeline_notebook.py .
```

## "No match" cutoffs

A new photo whose best score is below the cutoff is "no match". Test 1 set these on `set_1` (all three levels) plus 20 photos of other buildings (see the next section for the rules and results).

| Picker | Embedder | Cutoff |
|---|---|---|
| `first` | clip | 0.7796 (cosine similarity) |
| `first` | dinov2 | 0.6503 |
| `first` | megaloc | 0.1889 |
| `lightglue` | any | 21 matched points that survive RANSAC (set on MegaLoc's top 5) |

The `vlm` picker has no cutoff; the VLM answers 0 when nothing fits. The code is in `rewalk/match.py`.

On the AI-edited test photos the cutoffs are not far from the scores of real photos: the lowest correct MegaLoc score was 0.144 and the highest decoy 0.149. Treat them as a starting point on field photos.

## Test 1

Test 1 asks whether a VLM is needed to match photos. It compares CLIP, DINOv2 and MegaLoc (the top-5 retrieval), then three ways to make the final pick from MegaLoc's top 5: the first choice, LightGlue and the VLM (Luna). The rules were fixed in `plan.md` before the run ("Test 1 rules"), and the result is there too ("Milestone 3"). Short version: MegaLoc with the first choice is 97.2% right on the scored mild and hard photos (VLM 96.3%, LightGlue 76.9%), so no VLM is needed for matching. The test photos are AI-edited copies of the report photos, which are likely easier than real field photos.

```
uv run python scripts/test1.py
```

- It needs `data/` (the report PDF, `old_photos/`, `test_set/` and `test_set_v3/`) and, only for the first run, the Azure keys in `.env` for the VLM step.
- It writes to `results/test1/`: `summary.md` (all the tables), `per_photo.csv` (one row per scored photo), `calibration.csv`, and `negatives.txt` (the 20 other-building photos used as "no match" examples). The files hold names and ids only, no images.
- Everything slow is cached in `runs/test1_cache/` (the report photos, the embeddings, the LightGlue counts and the 162 VLM answers; gitignored). A second run reads the caches, makes no API calls, takes a few seconds and writes the same files. Delete a cache file to redo that part.
- The scoring functions are tested in `tests/test_test1.py` (`uv run pytest -q`).
- **It keeps the old reader** (`near_dup=False`: exact merge only, logos on 3 or more pages, no white filter), because the caches and cutoffs were made on it. It stops instead of calling the API when an answer is missing from the cache, unless you pass `--allow-api` (`uv run python scripts/test1.py --allow-api`).

## Test 2

Test 2 asks how well the whole tool works: matching, verdicts, whether the 3 runs agree, whether the model notices a wrong photo, and cost and time. The rules were fixed in `plan.md` before the run ("Test 2 rules"), and the result is there too ("Milestone 4"). Short version, for gpt-6-luna: the right verdict on 79.4% of the photos (aligned 82.5, mild 80.1, hard 75.4) against 33.8% for always answering "same"; repaired edits are the weak spot (56.7%, mostly called "same"); all 3 runs agree on 88.3%; the wrong photo is noticed 34.6% of the time (see the notes in `plan.md`); a full report of 26 items costs about $0.006 and 111 s.

```
uv run python scripts/test2.py
```

- It runs the whole tool (MegaLoc, first choice, verdicts) 3 times on all 9 sets of the test photos, then gives each real photo in `set_2` and `set_3` the most similar wrong report photo once.
- It needs `data/` and the Azure keys in `.env` for the first run (`AZURE_OPENAI_CHAT_*`; the model is the deployment name).
- **Call cap:** `CAP = 950` in the script is a hard limit on API calls, counting every retry (one test uses 849). It stops when the cap is reached and keeps what it has. Each failed call is retried twice (`MAX_RETRIES = 2`); the OpenAI client's own retries are turned off so that every call is counted. The count is saved in `runs/test2/luna/meta.json` after each call.
- **Price constants:** `PRICE_IN = 0.10` and `PRICE_OUT = 0.50` dollars per 1M tokens (gpt-6-luna, Global, short context), and `NEW_ASSESSMENT = 10_000` dollars. Change them when you test another model.
- **Cache:** matching is saved in `runs/test2/match/` (one run per set) and every answer in `runs/test2/luna/` (`run_<k>/<set>/verdicts.json`, `wrong_photo.json`); both are gitignored. A second run makes only the calls that are missing.
- **Re-run for free:** with the caches in place, run the same command. It makes no API call, takes a few seconds and rewrites `results/test2/` (`summary.md`, `per_photo.csv`, `wrong_photo.csv`) with identical files. To be sure nothing can call out, set invalid `AZURE_OPENAI_CHAT_*` values in the environment first (the script doesn't override values that are already set), then check that `calls` in `runs/test2/luna/meta.json` hasn't changed. Delete a cache file to redo that part.
- The scoring functions and the call budget are tested in `tests/test_test2.py` (`uv run pytest -q`).
- **It keeps the old reader too** (`near_dup=False`), and needs `--allow-api` to make any API call. Without that flag it stops when the cache is missing an answer, so a re-run can't spend money by mistake.
