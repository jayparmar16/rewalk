# Re-Walk

Re-Walk brings the photos in a Property Condition Assessment (PCA) report up to date.

You give it one PCA report (PDF) and a folder of new property photos. It finds which new photo shows the same thing as each report photo, keeps the most recent one, and says whether the item looks **same, worse, repaired, or can't tell**. It then writes a web report with the PDF page, the old image, the new image and the verdict.

The plan, the test design and the decisions so far are in `plan.md`.

**Project summary for a quick read:** [`docs/PROJECT_SUMMARY.md`](docs/PROJECT_SUMMARY.md) (what it does, the research behind it, the results).

![Re-Walk: from two drops to a finished run](docs/demo/rewalk-demo-1-start.gif)

![Re-Walk: reviewing and building the updated PDF](docs/demo/rewalk-demo-2-review.gif)

**Where things stand (2026-12-01):**
- Matching uses MegaLoc, and keeps its #1 if the score is at least 0.18. It was right on every real test photo.
- Verdicts come from Luna. The best verdict prompt so far (Test 3b, "describe each photo, then compare") gets 91 of 100 on the Dallas set. It is not in the app yet.
- Small damage is the hard part. More reasoning barely helps; how the photos are shown and compared does.
- What worked and what didn't: `plan.md`, "Where we are". All numbers: `results/findings.md`.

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
| `--no-verdict` | Skip the verdict step. No API calls are made. |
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

The home page has three numbered steps (the old report, this visit's photos, Start) and a list of reports:

- Choose the report PDF and a photo folder (or some photo files); Start stays off until both are chosen. "Advanced settings" holds the report date, the matcher (MegaLoc, DINOv2, CLIP) and whether to get verdicts. Matching always keeps MegaLoc's #1 when its score is at or above the cutoff (0.18); the LightGlue and VLM pickers were removed from the app and the CLI on 2026-12-01 (Tests 1b and 1f: they add cost and no right matches), and stay in `rewalk/match.py` for the test scripts. The report date is optional, as on the command line. Photo files that aren't JPEG, PNG or HEIC are skipped, and so are macOS `._*` files and `.DS_Store`. One upload can hold up to 5000 photos and 4 GB in all; a bigger one gets 413 ("too big") and leaves no run folder. Folder names are dropped and file names are cleaned; two files with the same name get `_2`, `_3`.
- The run starts in the background and the page shows five steps (read the report, check photo dates, match photos, check condition with AI, ready for you) with a progress bar. If you reload the page, it picks up the run that is going. A run that fails because the PDF has no date says so and opens "Advanced settings" at the report date. Runs go one at a time: a second upload waits in the queue.
- "Your reports" shows a card for each web run, newest first: state, "N of M decided", **Start reviewing** or **Continue review** (opens `/runs/<id>/review`) and a "Printable report" link. Runs made on the command line (`"source": "cli"`) are behind "Show research runs (N)". The list is read from disk, so it survives a restart.
- A failed run shows its error. If the app stops while a run is queued or running, that run shows as failed ("interrupted: the app stopped") the next time the app starts.

Each web run also saves `status.json` in its folder: the state, the options, the progress lines, the error if any, and the times. It is written through a temp file and swapped in, so a reader never sees half of it. It holds no keys. The API is `POST /api/runs`, `GET /api/runs` and `GET /api/runs/<id>`, plus the review and export calls below; the run folders are served at `/runs/<id>/`. The pages are `rewalk/static/index.html` (home) and `rewalk/static/review.html` (review); both use `rewalk/static/logic.js` (checked by `tests/js/logic_check.js`, run from pytest when Node is installed). They are plain HTML, CSS and JS with no build step, made for a laptop; they work on a phone-width screen but are not designed for it.

### Review, re-pick and export

A finished web run is reviewed on its own page, `/runs/<id>/review`. `report.html` is a plain printable report; opened from the app it only adds an "Open in review" link and the CSV link.

The review page has a queue on the left (Needs you, Looks fine, All, Not matched, No new photo), the old and new photo in the middle (side by side, slider or flip) and the report page, the report text, the top 5 matches and a note on the right. Keys: A use the new photo, K keep the old one, W not the same spot, 1-4 the condition (same, worse, repaired, can't tell), up/down move, S change the compare mode, hold Space to flip. "Needs you" holds the photos with a flag, no verdict or a failed verdict; "Approve the N that look fine" approves the rest in one go. Build updated PDF turns on when every photo is decided and leads to a page with the PDF, the CSV and the changes, worst first.

- **Review.** Each photo gets Use the new photo (`accepted`, or `changed` when you set a condition other than the AI's), Keep the old photo or Not the same spot (`wrong_match`), Undo (`clear`) and a note (up to 2000 characters, saved when you leave the box). The header shows "N of M decided", and the home page shows it for the run. A review is saved at once to `runs/<id>/review.json` (one entry per report photo: status `accepted`, `changed` or `wrong_match`, the verdict for `changed`, the match for `wrong_match`, the note, the time) and survives a reload.
- **Why this match.** A fold-out in the right column shows the 5 report photos that look most like the new photo, each with its similarity score and caption; the one the tool chose is outlined. "Use this one" records another candidate as the reviewer's match; "None of these" keeps the old photo. A new pick does not re-run the verdict: the AI verdict was for the first match, and the card says so.
- **Needs review.** A photo is flagged, and goes in "Needs you", when the first-choice score is under 1.5 times the cutoff (LightGlue: under 2 times), `same_item` is not "yes", the AI said "same" (Test 2: repairs are often called "same"), or the verdict call failed. With verdicts off, only the score flags apply.
- **Report text.** The right column has the first 600 characters of the report page text, and the title is the item name from the report (the iPlan "Item / Description" block plus the condition, for example "Exterior Brick Wall- New Addition, Good"; for other layouts, the text just under or over the photo; the photo id if there is none).
- **AI use.** The printable report's header shows "AI use: 26 AI calls, 35k tokens, $0.0057, 2 min" (calls, tokens, dollars from `PRICE_IN` and `PRICE_OUT` in `pipeline.py`, and the run's time). With verdicts off it says "no AI calls".
- **CSV.** "Download CSV" gives `rewalk_<id>.csv` (UTF-8 with a BOM, so Excel reads it), one row per replaced photo with 15 columns: report photo, item, pages, old image, new photo, match score, AI same item, AI verdict, AI reason, needs review because, review, reviewer verdict, re-picked match, note, reviewed at. A cell that starts with `=`, `+`, `-`, `@`, a tab or a CR gets a leading `'`, so a formula in the PDF text or in a note stays text.
- **API.** `GET /api/runs/<id>/review` returns the saved reviews; `POST` takes `{report_photo, status: accepted|changed|wrong_match|clear, verdict, match, note}` (`clear` removes the review). `verdict` goes only with `changed` (one of same, worse, repaired, cant_tell); `match` only with `wrong_match` and must be `none` or an id from that photo's top 5; the photo must be one the run replaced. Errors: 422 for a wrong type or too long a note, 400 for the rules above, 409 for a run that is not done, 404 for an unknown run. `GET /api/runs/<id>/export.csv` is the CSV. A run id is only compared with the folder names; it is never made into a path. The Host and Origin checks cover these routes too.

### The updated PDF

- **Make updated PDF.** The button works only when every replaced photo has a decision ("Build updated PDF · 7 left" until then). It copies `inputs/report.pdf` (never changed) to `report_updated.pdf` in the run folder, with each approved new photo in the place of the old one, at every place the old photo is printed. A re-picked photo goes in at the report photo the reviewer chose. The new photo is centre-cropped to the old photo's shape and cut to at most 150 dpi, so the file is about 1.4 times the original. Each swapped photo has a small "Photo updated <date>" line under it, and the last page(s), "Updated photos", list each one (pages, item, old and new date, AI verdict, decision). Then the done page offers "Download updated PDF"; if you change a decision afterwards, the button says "Rebuild PDF". It refuses (409, with the reason shown in the page) when photos are undecided, when two new photos were picked for one report photo, when every photo was kept, or for a run made before this feature (re-run it). An image with a soft mask loses the mask, and one drawn rotated or mirrored is left as it was and listed in the notes.
- **API.** `POST /api/runs/<id>/pdf` makes it (returns `{photos, places, skipped, at}`), `GET /api/runs/<id>/pdf` says when it was made (`{}` if never), and `GET /api/runs/<id>/report_updated.pdf` downloads it. The Host and Origin checks cover them.

## What a run saves

```
runs/<date-time>/
  inputs/report.pdf, inputs/photos/   copies of what you gave it
  report_photos/                      the report photos, as JPEG
  pages/                              the PDF pages that have photos, as PNG
  photos/                             a small JPEG of every new photo
  results.json                        everything the report shows
  review.json                         reviewer decisions (web app, written on the first review)
  report_updated.pdf, .json           the updated PDF and when it was made (web app, after "Make updated PDF")
  status.json                         state and progress (web app runs only)
  report.html                         open this one
```

`report.html` shows summary counts, verdict filter buttons (they need JavaScript; without it every card shows) and one large card for each replaced report photo (PDF page or pages, old image, new image, verdict), worst first. It prints cleanly and links back to the runs list. Below that it lists set-aside photos, photos with no match, older photos beaten by a newer one, and report photos with no new photo. All paths in it are relative, so the folder can be moved.

New `results.json` fields: each report photo has `caption` (the item name, or "") next to `text`; each replaced, newer-found and no-match row has `top` (the 5 closest report photos as `{id, score}`, best first; the score is the cosine similarity); each replaced row has `flags` (the "needs review" reasons, `[]` if none); and `usage` has `calls`, `tokens_in`, `tokens_out`, `seconds` (model time), `run_seconds` (the whole run) and `dollars`. Older runs lack these; their reports and CSV still work.

## Dallas test set

AI-edited copies of 25 photos from the Dallas City Hall and Garage PCA (Feb 2026): each photo has a same, minor, moderate, severe and repaired version, 125 in all. They are private test photos, kept local, and the report photos already show a named deficiency, so each edit has a known answer. Made with `gpt-image-1.5`; plan.md ("Dallas test set: done") has the details, the cost (about $15.29) and the matching result (every photo of every category lands on its own report photo).

- **Files:** `data/reports/dallas_2026/report.pdf` (the report), `data/old_photos/dallas_2026/` (its 72 photos), `data/report_context_dallas.csv` (what each photo shows and why it was or wasn't used), and in `data/test_set_dallas/`: `same/ minor/ moderate/ severe/ repaired/` (25 images each, one per report photo, so the tool can run on one folder), `answer_key.csv` (expected verdict, exact prompt, tokens, eye-check mark), `prompts.csv` (the 125 prompts) and `README.md` (the 25 picks).
- **Rebuild the viewer** (report photo and its deficiency, then the five edits, each markable too subtle / right / too strong; open `data/test_set_dallas/index.html`):

```
uv run python scripts/severity_viewer.py --set dallas
```

- **Make more images:** change `prompts.csv`, then run the dry run (free, the default: no network, placeholders in a temp folder). `--go` really calls the image API and is **paid**, about $0.11 per image; made images are skipped, so a rerun only makes what is missing.

```
uv run python scripts/make_severity_edits.py --set dallas                # dry run
uv run python scripts/make_severity_edits.py --set dallas --only 5 --go  # PAID: 5 per category
```

## Tests and notebook

```
uv run pytest -q
```

The tests use a fake model and a small generated PDF. They need no keys and no GPU.

To browse every test (its rules, the photos, what each model answered, and the numbers), run `uv run python scripts/test_site.py` and open `runs/test_site/index.html`. It is built from `plan.md`, `results/` and the caches, works offline, makes no model call, and sits in the gitignored `runs/` because it holds the private photos.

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
| `first` | megaloc | **0.18** (the app's default; Test 1 set 0.1889, Test 1f 0.2011, the user chose 0.18) |

The app always uses the first choice (MegaLoc's #1). The LightGlue (21 points after RANSAC) and VLM pickers stay in `rewalk/match.py` for the test scripts only.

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

## Test 1b

Test 1b is a harder version of Test 1: the gallery also holds 701 photos from 8 other report PDFs (distractors), SigLIP 2 joins CLIP, DINOv2 and MegaLoc, and a local Qwen3.5 4B is tried as a picker next to the first choice, LightGlue and Luna. The rules were fixed in `plan.md` before the run ("Test 1b rules"), and the result is there too ("Test 1b: done"). Short version: MegaLoc is still the best embedder (104 of 104 top-5 on scored mild and hard photos with the distractors); on those photos Luna picks 94.4% right, the first choice 89.8% (it misses the 90% bar by one photo, because its cutoff rose to 0.2801 once the distractors were added), LightGlue 65.7% and Qwen 0% (its answers use the image number, not the candidate number; see `plan.md`). Under the rule Luna wins; the pipeline default was not changed.

```
uv run python scripts/test1b.py              # no API call
uv run python scripts/test1b.py --allow-api  # make the missing Luna calls
```

- It needs `data/` (all the report PDFs and `old_photos/`, `test_set/`, `test_set_v3/`). It writes to `results/test1b/`: `summary.md` (all the tables), `per_photo.csv`, `calibration.csv` and `distractors.txt`. The files hold names and ids only, no images.
- **Caches** are in `runs/test1b_cache/` (gitignored): the report photos of the 9 PDFs, the embeddings, the LightGlue counts, `vlm_luna.json` (162 answers), `vlm_qwen.json` (162 answers) and `timing.json`. With the caches in place the command makes no call, takes a few seconds and writes identical files. Delete a cache file to redo that part.
- **Luna** (the only paid part): without `--allow-api` its column says "not run" and the pass rule is "not decided"; with it, the missing calls are made with the Azure keys in `.env`, capped at 200 calls (`LUNA_CAP`, retries counted). The run used 162 calls, 258,185 input and 34,440 output tokens, $0.043 at $0.10 and $0.50 per 1M.
- **Qwen runs locally in Ollama** (free, nothing leaves the machine). Install Ollama, run `ollama pull qwen3.5:4b` and keep it running; the script sets `REWALK_VLM_BASE_URL=http://localhost:11434` and `REWALK_VLM_MODEL=qwen3.5:4b` itself, only for the Qwen part. It runs Qwen when `vlm_qwen.json` has no answer (so a first run needs Ollama), and stops the model afterwards to free the GPU.
- **Local VLM mode** (`rewalk/llm.py`): any code that calls `llm.ask_json`, including the verdicts, talks to a local Ollama model instead of Azure when both `REWALK_VLM_BASE_URL` and `REWALK_VLM_MODEL` are set (the URL may end in `/v1`). It uses Ollama's own `/api/chat` with thinking off, the schema as `format` and temperature 0. **Context:** it sets `num_ctx` to 16384 (`LOCAL_CTX`) on every call, because Ollama otherwise loads the model's full 262144-token context (about 10 GB), which does not fit an RTX 3080 and runs partly on the CPU. 6 images fit easily in 16k. Only the Qwen answers of Test 1b were made this way; the app's default is still Azure.
- The scoring functions, the call cap, the retry rule and the local-VLM switch are tested in `tests/test_test1b.py` (`uv run pytest -q`).
- It uses the new reader (`near_dup=True`). Test 1 and Test 2 keep the old one, and their results are not changed by this test.

## Test 1d

Test 1d tries lettered candidates (a `Candidate A:` text label before each image, the answer is a letter) for two local models, Qwen3.5 4B and Gemma 4 12B, and then runs both on the Test 2 verdicts. Rules and results: `plan.md` ("Test 1d rules", "Test 1d: done"). Short version: on the 20-photo check Qwen got 4 of 20 with letters (3 of 20 with numbers) and Gemma 11 of 20 with letters (7 of 20 with numbers); on all 162 scored photos Gemma with letters picks 58 of 108 mild and hard photos (53.7%; first choice 89.8%, Luna 94.4%). Local verdict accuracy is 34.5% for Qwen and 6.5% for Gemma, against 79.4% for Luna and 33.8% for always answering "same". Gemma 4 on Ollama 0.40.18 sees only one image when a message holds several, so its number-prompt and verdict results are not a fair test (the letter prompt sends one image per message). Neither local model is usable; the first choice stays the free default and Luna the verdict model.

```
uv run python scripts/test1d.py                          # Ollama running, both models pulled; no paid call
uv run python scripts/test2.py --model qwen3.5:4b        # local verdicts, free
uv run python scripts/test2.py --model gemma4:12b-it-qat
```

- Results: `results/test1d/` (`summary.md`, `per_photo.csv`), `results/test2_qwen3.5-4b/` and `results/test2_gemma4-12b-it-qat/`. Caches (gitignored): `runs/test1d_cache/`, `runs/test2/<model>/`. With the caches in place the commands make no call and write identical files.
- `llm.ask_json(..., labels=[...])` sends each label right before its image (one message per image with Ollama, interleaved parts in one message with Azure). Without `labels` the requests are unchanged.
- `scripts/test2.py --model <tag>` needs no `--allow-api` (local calls are free), uses one worker and a cap of 1200 calls; Luna's run (no flag) is unchanged.
- Tests: `tests/test_test1d.py` and `tests/test_test2.py` (`uv run pytest -q`).

## Test 1e

Test 1e gives the two local models (Qwen3.5 4B, Gemma 4 12B) thinking, with the reason first in the answer (**T**), and thinking plus one worked example shown as earlier turns (**TE**). It checks a picker task on 10 photos and a verdict task on 10 real photos, then runs the best passing picker setup on all 162 scored photos if that takes under 3 hours. Rules and results: `plan.md` ("Test 1e rules", "Test 1e: done"). Short version: picker on 10 photos, Qwen T 8, TE 6, Gemma T 6, TE 5 (but "always A" gets 10 of 10 on those photos); verdicts on 10 photos, Qwen T 7, TE 3, Gemma T 0 (it answered `cant_tell` every time because it saw only one of the two photos), TE 7, against Luna 8 and always "same" 4. Step 2, Gemma T on all 162: 59 of 108 mild and hard right (54.6%; Test 1d without thinking 58, first choice 97, Luna 102). Qwen's step 2 was not run (about 3.3 h, over the limit; about 18 answers are cached). Thinking is slow (14 to 84 s per call) and does not make the local models usable.

```
uv run python scripts/test1e.py                         # Ollama running, both models pulled; no paid call; a re-run uses the cache
uv run python scripts/test1e.py --fit                   # only the fit check and a time estimate
```

- Results: `results/test1e/` (`summary.md`, `picker_step1.csv`, `verdict_step1.csv`, `per_photo.csv`). Caches (gitignored): `runs/test1e_cache/`; a cache made with other settings or messages must be removed first.
- New in `rewalk/llm.py` (local models only; without these options the requests are unchanged): `llm.local_model(model, think=True)` (or `REWALK_VLM_THINK=1`) turns thinking on and adds `thinking_chars` to `_usage`; `llm.ask_json(..., examples=[{"role", "content", "images"}])` sends earlier turns before the real messages; `llm.ContextFull` is raised when Ollama stops with `done_reason: "length"` (the context ran out). `REWALK_VLM_NUM_CTX` still sets the context size (Test 1e uses 32768).

## Test 1f

Test 1f looks for a fairer "no match" cutoff for MegaLoc's #1 (the first choice). In Test 1b the cutoff rose to 0.2801 because most of the 20 "no match" examples (negatives) come from the same PDFs as the distractors, so a negative often found another photo of its own building. Test 1f matches each negative **without the photos of its own report**, sets the cutoff again with the Test 1 rule, and checks it on 40 new negatives that set no cutoff. Rules and results: `plan.md` ("Test 1f rules", "Test 1f: done"). Short version: on the distractor gallery the cutoff falls from 0.2801 to **0.2011** and the first choice gets 104 of 108 mild and hard photos right (96.3%; Test 1b's first choice 97, Luna 102). By the rule's count (the 162 scored photos plus the 40 new negatives) 0.2011 gets 197 of 202 and the app's 0.1889 gets 195, so the app's cutoff should change to 0.2011 (a separate commit, not part of this test). The margin is small. On the Meridian gallery alone the cutoff stays 0.1889.

```
uv run python scripts/test1f.py     # no API call, no Ollama
```

- It writes to `results/test1f/`: `summary.md` (all the tables, including the check that the code reproduces Test 1b), `negatives.csv` (the 20 + 40 negatives, with their #1, score and matched or rejected at each cutoff), `scored.csv`, `calibration.csv`, `new_negatives.txt` and `matched_negatives.png` (a contact sheet of the matched negatives, each next to its #1).
- Test 1b's MegaLoc vectors are reused; the 40 new negatives are embedded once (GPU) into `runs/test1f_cache/` (gitignored). With the cache in place the command embeds nothing and writes identical files.
- Tests: `tests/test_test1f.py` (own report left out, the new negatives, the cutoff rule, the decision rule). `scripts/test1.py` got a small `negative_pool()` (same 20 negatives as before).

## Test 3 and Test 3b (verdicts on the Dallas set)

Test 3 scores verdicts on 100 Dallas pairs: 25 report photos x minor, moderate, severe and repaired. "same" is not scored. The prompt gives the report's deficiency and recommendation text. Rules and results: `plan.md` ("Test 3 rules", "Test 3b rules") and `results/test3/`, `results/test3b/`.

| Setup | Minor | Moderate | Severe | Repaired | Total |
|---|---|---|---|---|---|
| Luna, high reasoning (3 runs) | 12.0 | 19.7 | 24.7 | 23.0 | 79.3 |
| Luna, default reasoning | 11 | 20 | 24 | 23 | 78 |
| Qwen 4B, thinking on (local) | 9 | 18 | 22 | 25 | 74 |
| Qwen 4B, thinking off (local) | 15 | 16 | 22 | 18 | 71 |
| **Luna, describe-then-compare prompt (Test 3b)** | **18** | **24** | **25** | **24** | **91** |

- Run: `PYTHONUTF8=1 uv run python scripts/test3.py` and `scripts/test3b.py`. The answers are cached in `runs/test3_cache/`, so a re-run makes no calls.
- `REWALK_VLM_REASONING=high` sends `reasoning_effort`, and `REWALK_VLM_DETAIL=high` sets the image detail (both Azure only; unset sends nothing).
- **Test 4** adds classic vision to guide Luna. It uses a change map from LightGlue alignment and DINOv2 patch differences (`rewalk/change_map.py`), and sends close-ups of the changed areas or a 2 x 2 zoom grid (`scripts/test4.py`, `results/test4/`). Result:
  - aligned photos 92, close-ups 90, zoom grid 93, against 91 without; within noise.
  - The zoom grid catches more minor damage (80% against 72%), but it also calls more unchanged photos "worse" (28% against 16%), so sensitivity (d') does not improve.
- **Test 5** measures selective prediction (`k = 5` runs on the 100 Dallas pairs with Test 3b's prompt, plus a free Meridian Test 2 `k = 3` cross-check; `scripts/test5.py`, `results/test5/`). Run `PYTHONUTF8=1 uv run python scripts/test5.py` (no flags: free, reads caches), `--go` (paid Luna, cap $0.60), `--qwen` (free local Qwen3.5 4B, thinking off). Result:
  - **Luna (`k = 5`):** mean 89.4/100 (majority 90). `5/5` voting alone gives 95.0% coverage at 8.4% risk (8 errors, 7 are `"same"` misses); **`flag_same` gives 91.0% coverage at 1.1% risk (98.9% precision)** and **`non-same & 5/5` gives 88.0% coverage at 1.1% risk** ($0.060 per 26-item report). On Meridian Test 2 (`k = 3`, 231 pairs): `non-same & 3/3` gives 47.6% coverage at 2.7% risk (97.3% precision).
  - **Qwen3.5 4B (local, thinking off, `k = 5`, 4.2 s/call):** mean 89.6/100 (majority 94: minor 21, moderate 23, severe 25, repaired 25). `5/5` voting gives **68.0% coverage at 0.0% risk** (0/68 errors), `>=4/5` gives **91.0% coverage at 2.2% risk**, `>=3/5` gives **97.0% coverage at 3.1% risk**, and `flag_same` gives **74.0% coverage at 0.0% risk**.
