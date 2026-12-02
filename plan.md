# Re-Walk: Plan

**Team:** Jay Parmar and Ritvik Panchbhaiya. **Due:** Fri Dec 4, 2026.

## What we're building

An AI tool that brings the photos in a Property Condition Assessment (PCA) up to date.

You give it one PCA report (PDF) and a folder of property photos. It finds which new photo shows the same thing as each report photo, keeps the most recent one, and says whether the item looks **same, worse, repaired, or can't tell**. It then makes a web report showing the PDF page, the old image, the image replacing it, and the verdict.

It works on any PCA PDF with real images in it. Meridian is only our test set.

**Words you need**

- **PCA:** an engineer's report on the condition of a building.
- **VLM:** an AI that can look at pictures and answer questions about them, like GPT, Claude or Qwen.
- **Similarity model:** a simpler AI that only scores how alike two pictures are. We'll test CLIP, DINOv2 and MegaLoc.
- **LightGlue:** a free tool that checks whether two photos show the same spot by lining up points, like window corners.

## Flow charts

**1. The project**

```
  Choose test report (Meridian)
              |
              v
  Take new photos (Nov 14)            Build the tool
              |                             |
              v                             |
  Make AI edits and answer key              |
              |                             |
              +--------------+--------------+
                             |
                             v
           Test 1: do we need a VLM to match photos?
                             |
                             v
           Test 2: how well does the whole tool work?
                             |
                             v
                 Write-up and submit (Dec 4)
```

**2. What the tool does**

```
  PCA report (PDF)                 Folder of new photos
         |                                  |
         v                                  v
  Find each photo, its             Read each photo's date
  page and its item                         |
         |                                  |
         +----------------+-----------------+
                          |
                          v
            Match new photos to report photos
                          |
                          v
               Pick the most recent match
                          |
                          v
            Compare old and new: same, worse,
                repaired or can't tell
                          |
                          v
            Web report: PDF page, old image,
                 new image and verdict
```

**3. What happens to each new photo**

```
  New photo
      |
      v
  Has a stored date? ---------- no ---> List: "needs a date"
      |
     yes
      |
      v
  Newer than the report? ------ no ---> List: "older than report"
      |
     yes
      |
      v
  Matches a report photo? ----- no ---> List: "no match"
      |
     yes
      |
      v
  Newest photo for that ------- no ---> List: "newer photo found"
  report photo?
      |
     yes
      |
      v
  Replaces the report photo and gets a verdict
```

**4. Test 1: do we need a VLM to match photos?**

```
       Report photos + test photos + answer key
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
    CLIP (baseline)     DINOv2           MegaLoc
          |                |                |
          +----------------+----------------+
                           |
                           v
             Best one becomes the matcher
                           |
                           v
             Its top 5 choices for a photo
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
  Its first choice     LightGlue          A VLM
                        checks           chooses
          |                |                |
          +----------------+----------------+
                           |
                           v
             Is a free option good enough?
                  |                 |
                 yes                no
                  |                 |
                  v                 v
            Match without    VLM picks from
                a VLM           the top 5
```

**5. Test 2: how well does the whole tool work?**

```
              Test photos + answer key
                         |
                         v
          Run the tool with each model:
       GPT on Azure, Claude and Qwen, 3 runs each
                         |
                         v
          Right match?  Right verdict?
          Same answer on every run?
          Noticed a wrong photo?
          Cost and time per item?
```

## In scope

**The tool**

1. Takes one PCA PDF and a folder of photos.
2. Reads any PCA PDF with real images: finds each photo, its page, and the item and rating that go with it.
3. Reads each new photo's stored date and the report's date.
4. Sets aside photos with no date, or older than the report.
5. Matches each remaining photo to a report photo, or says "no match".
6. If several photos match one report photo, keeps the newest.
7. Compares old and new, and gives a verdict with a one-line reason.
8. Makes a web report with the PDF page, old image, new image and verdict. It also lists set-aside photos, unmatched photos, and report photos with no new photo.
9. Runs on Azure OpenAI models.

**The test set**

1. The Meridian report (2120 13th St NW, March 2018), with its 51 photos already pulled out.
2. New photos of Meridian taken from the sidewalk.
3. AI-edited copies of the report's photos and of our new photos. Jay makes these.
4. A few unrelated photos, to check that the tool can say "no match".
5. An answer key listing, for each photo, which report image it belongs to and whether it's same, worse, repaired or can't tell.
6. Goal: at least 40 test photos with known answers.

**Test 1: do we need a VLM to match photos?**

- Test on AI-edited copies of the report's photos, and on our new Meridian photos.
- **Step 1:** run CLIP, DINOv2 and MegaLoc on the same photos. Count how often each puts the right report photo first, and in its top 5. The best one becomes the matcher. CLIP stays only as the baseline the proposal names.
- **Step 2:** from the matcher's top 5, compare three ways to make the final pick: its first choice, LightGlue, and a VLM.
- Set each model's "no match" cutoff on a small practice set first.
- A free option is good enough if, on our new Meridian photos, it gets at least 90% right and is no more than 5 points behind the VLM. Fix these numbers before running the test.
- New photos decide the result because AI-edited copies share most of their pixels with the original, which makes them easy to match.
- Use LightGlue with its DISK or ALIKED points, because SuperPoint's license is restrictive.
- Not using: DINOv3, which has a custom license, and Azure's image embeddings, which Microsoft is retiring.

**Test 2: how well does the whole tool work?**

- Run GPT on Azure, Claude and Qwen, three times each, on the same photos.
- Score matching using the method Test 1 picked.
- Score verdicts, compared against always answering "same".
- Check whether each model's answers stay the same across runs.
- Give a wrong photo on purpose and see if the model notices.
- Record cost and time per item, compared with about $10,000 for a new assessment.

**Also in scope**

- Check the report reader by hand on the other PCAs we've already downloaded. Today's script only handles two report layouts, so it needs reworking.
- Update the proposal and get the professor's OK (see below).
- Final write-up.

## Not in scope for now

- UI design. We'll talk about it later.
- Changing the PDF itself. The output is the web report only.
- Scanned PDFs, where each page is just a picture.
- Letting AI guess a photo's date.

## Rules for the test photos

- Stay on the public sidewalk, on a weekend in daylight, together. No climbing, entering or drones.
- Blur faces and license plates before any photo goes to an AI service.
- Photos with the answer "same" also get a no-change AI edit, so the AI look can't give away the answer.
- Edited photos keep the original photo's date. AI editors often remove it.
- File names must not reveal the answer.
- Mark every shared edited photo "AI-edited", because it shows fake damage on a real school.
- Don't post report photos publicly without the professor's OK.

## Proposal changes

- **Scope:** any PCA, with Meridian as the test set, in place of "DC buildings".
- **Data:** one real report, plus our new photos and AI-edited copies.
- **"Known changes" row:** measure how many AI-made changes the tool catches. Compare against always answering "same", because the report's text can't know about our edits.
- **Matching row:** keep CLIP as the baseline, and add DINOv2, MegaLoc and LightGlue as the options being tested.

## Calendar

| Dates | What happens |
|---|---|
| Nov 9-13 | Professor's OK, set up model access, build the report reader, check it on the downloaded PCAs |
| Nov 14-15 | Photograph Meridian, with Nov 15 for reshoots |
| Nov 16-20 | Jay makes AI edits and the answer key. Build date check, matching, verdict and a basic web report |
| Nov 21-25 | Test 1, then lock in how matching works |
| Nov 26-29 | Test 2 (Thanksgiving is Nov 26) |
| Nov 30-Dec 4 | Fixes, web report, write-up, submit |

## Still to confirm

- Does the professor approve these changes?
- Do we have Azure OpenAI access, and which model is deployed?
- Where will Qwen run? It needs a GPU or a hosted service.

## Model links

- [DINOv2](https://github.com/facebookresearch/dinov2), Apache 2.0 license
- [MegaLoc](https://github.com/gmberton/MegaLoc), MIT license
- [LightGlue](https://github.com/cvg/LightGlue), Apache 2.0 license

## Decisions log (Nov 24-29)

This section records what was decided after the plan above was written. Where it disagrees with the plan, this section wins. Read it first when picking the work up in a new session.

### Test photos

- **No real sidewalk photos.** They're out of scope. AI-edited copies of the report photos stand in for new photos in both tests. The write-up must say so, and say that AI edits are likely easier to match than field photos.
- **v1** (68 photos, mixed edits) is archived in `archive/test_set_v1_2026-11-24/`.
- **v2, the "aligned" level**, is in `data/test_set/`: 26 items × 3 edits (same, worse, repaired) + 4 decoys = 82 photos in `set_1`-`set_3`, made with `gpt-image-1.5` at high input fidelity. The camera, framing and light are unchanged. Repaired edits are subtle on B2021-01, G2041-02, G2042-02 and G2031-01. `G2041-03_1` is the same picture as `B2011-02_2` (see the `also_matches` column).
- **v3, capture variations, is made** (Nov 29), in `data/test_set_v3/` (open its `index.html`). Every v2 photo gets two re-shoots, graded by severity as in HPatches, Revisited Oxford/Paris and ImageNet-C:
  - **Mild:** the camera is turned about 15° by AI (`gpt-image-1.5` at low input fidelity, so the camera can move), then light motion blur is added in code.
  - **Hard:** the camera is turned about 30° by AI, then code zooms to 75% of the view and adds gentle motion and defocus blur.
  - That's 164 images: 52 each of same, worse and repaired, plus 8 decoys. They're in `mild/set_1-3` and `hard/set_1-3`; each set matches the v2 set, so it has one image of every report photo.
  - `raw/` holds the AI result before blur and zoom, so the code effects can be re-tuned for free.
  - The answer key adds `level`, `base_photo` and token counts. The run used 72k input and 318k output tokens, roughly $11-14 at list prices.
  - A review found no label drift. Made by `scripts/make_capture_variations.py`. The pilots are in `data/pilot_v3/` and `data/pilot_v3b/`.
- **Per report photo: 9 test images**, 3 conditions × 3 levels (aligned, mild, hard). 246 in all, with the decoys. Test 1 and Test 2 report accuracy by level.
- `notebooks/make_ai_edits.ipynb` makes the test sets. It's generated from `scripts/build_ai_edits_notebook.py`, and `scripts/build_viewer.py` builds the review page.

### Platform requirements (agreed in the requirements interview)

- **App:** a local web app, with FastAPI and one plain HTML/JS page. Upload a PCA PDF and a photo folder (JPEG, PNG or HEIC); the run happens in the background with progress shown. Each run is saved as `runs/<date-time>/` with its inputs, `results.json` and the report, and the home page lists past runs. It runs on localhost for one user, with no login.
- **Code:** a modular `rewalk/` package, one module per stage, with simple lines. `notebooks/pipeline.ipynb` holds the core functions as separate cells for testing and experimenting; it's a sandbox and may drift from the package.
- **Report reader:** generic for any PCA PDF.
  - Every image at least 150 px on each side is a report photo.
  - Images that appear on 3 or more pages are dropped as logos (changed on 2026-11-30: 6 or more, with near-duplicates merged; see "Reader check and UI").
  - Identical images are merged, keeping their page list.
  - The black-image (soft mask) and CMYK bugs are fixed.
  - No item parsing: the verdict gets the text of the photo's page as context.
- **Report date:** read from the PDF; `--report-date` overrides it. Stop with an error if neither gives a date.
- **Photo date:** stored date only. Photos with no date, or older than the report, are set aside.
- **Matching:** run locally. Embedding retrieval (CLIP ViT-L/14 baseline, DINOv2 ViT-B/14, MegaLoc), then the top 5 are re-checked by LightGlue (DISK) or the VLM. DINOv2 was the default until Test 1 decided; Test 1 chose MegaLoc with the first-choice picker (see Milestone 3). The newest photo per report photo wins.
- **Verdict:** `{same_item: yes/no/unsure, verdict: same/worse/repaired/cant_tell, reason: one line}`.
- **Models:** use **Luna** for everything first (gpt-5.6-luna until Nov 30, then **gpt-6-luna**) (verdicts and the Test 1 VLM). Its endpoint and key are separate from the image model's (`AZURE_OPENAI_CHAT_*` in `.env`). Once everything works with Luna, try others: Claude Sonnet 5.5 and Qwen are both on the same Azure resource as the image model. The "sol" models need a different set of credentials; ask the user when they're needed.
- **Test 1:** set the no-match cutoff on `set_1` plus about 20 unedited photos of other schools, and score on `set_2` and `set_3`, plus v3 once it exists. The pass rule stays: at least 90% right, and no more than 5 points behind the VLM.
- **Test 2:** as in the plan, with Luna first.
- **Machine:** the work moves to the user's PC (RTX 3080 10 GB, 32 GB RAM, 200+ GB free). Use Python 3.12 or 3.13 with uv (`pyproject.toml`), because PyTorch has no 3.15 wheels.
- **Milestones:**
  1. The package and notebook. **Done 2026-11-29.**
  2. The FastAPI app. **Done 2026-11-30.**
  3. Test 1, its harness and its run. **Done 2026-11-30.**
  4. Test 2, its harness and its run. **Done 2026-11-30**, with Luna only; Claude Sonnet 5.5 and Qwen are still to run.
- **Agents:** Claude plans. Two Sonnet 5.5 subagents at high effort do the work: a developer, who writes simple code and small pytest tests with a fake model, and a verifier, who runs the tests and a real run, checks the code against these requirements, and updates `README.md` and `plan.md`. Azure calls are allowed.
- **Docs:** only `README.md` and `plan.md`.
- **Git:** a baseline commit on `master`; development happens on a `platform` branch. Nothing is pushed anywhere, because the report photos stay private.

### Milestone 1: done (2026-11-29)

The package, the CLI, the notebook and the tests are built and checked. `uv run pytest -q` passes (10 tests). `README.md` has setup, flags and the run-folder layout.

- **Code:** `rewalk/` has `pdf.py`, `photos.py`, `match.py`, `llm.py`, `verdict.py`, `web_report.py` and `pipeline.py`; the CLI is `python -m rewalk`. `scripts/build_pipeline_notebook.py` copies the module code into `notebooks/pipeline.ipynb` (the notebook runs end to end).
- **New deps:** `torch` and `torchvision` (from the `pytorch-cu128` index), `transformers`, `lightglue` (from GitHub), `pillow-heif`. `lightglue` needs git on PATH.
- **OpenAI client:** the plain `OpenAI` class with `base_url = <scheme>://<host>/openai/v1/` (taken from `AZURE_OPENAI_CHAT_ENDPOINT`, so any path on it is ignored), `api_key` from `AZURE_OPENAI_CHAT_API_KEY`, and `model` = the deployment name. There's no `AzureOpenAI` class and no `api-version`. Answers use strict `json_schema`.
- **Provisional no-match cutoffs** (replaced by the Test 1 cutoffs in Milestone 3; eyeballed on one `set_1` run; Test 1 sets the real ones): `first` picker, cosine similarity of the top 1: clip 0.75, dinov2 0.41, megaloc 0.30. `lightglue` picker: 30 matched points after RANSAC (wrong pairs reached 15). The `vlm` picker has no cutoff; the VLM answers 0.
- **Quick `set_1` results** (28 photos: 26 real, 2 decoys; `first` picker, top 1 only): dinov2 got 25 of 26 right and rejected 1 of 2 decoys; megaloc got 26 of 26 and rejected 2 of 2; clip got 23 of 26 and rejected 0 of 2.
- **Verdicts on `set_1`** (dinov2, Luna, 26 calls, about 80 seconds in all): 18 of 25 right on correctly matched photos. Worse 7 of 7, same 8 of 9, repaired 3 of 9 (6 called "same", 1 same called "repaired"). The one decoy that got through to the verdict was called `cant_tell` with `same_item: no`. The subtle repaired edits are where it fails.
- **Near-duplicate report photos.** The reader (the old one; the new one merges near-duplicates and finds 225 photos, see "Reader check and UI") finds 453 images on the Meridian PDF, not 51. It merges only byte-identical images, so the PDF's recompressed copies of the same picture stay as separate report photos with different `source_sha256`. Test 1 scoring must credit a match to any report photo that is the same picture as the answer key's. The developer used a 32x24 grayscale correlation above 0.95 (plus a `source_sha256` match against `data/old_photos/meridian_2018/`).
- **Report-reader facts for the other PDFs:** the PDF metadata date is wrong on `mpd4d_2014` and `mpd5d_2014`, so use `--report-date` for those. `mpd5d_2021` gives 0 photos, but it is NOT scanned: it is a native PDF with text whose photo frames are empty (no image is embedded). With 0 report photos every usable new photo goes to "no match".
- **Report date:** a PDF date like `D:00000000` counts as no date. The error with no date and no override is a one-line message from the CLI.
- **Known gaps (small), fixed in milestone 2:** a corrupt or non-image file with a photo extension (such as a macOS `._x.jpg`) crashed the run, and a failed run left an empty `runs/<date-time>/` folder. Still open: the report shows the LightGlue score as a point count, not a similarity.

### Milestone 2: done (2026-11-30)

The FastAPI app is built and checked. `uv run pytest -q` passes (30 tests).

- **Code:** `rewalk/app.py` (the app, `python -m rewalk.app [--port N]`), `rewalk/static/index.html` (the one page, plain JS, all server text goes in with `textContent`), `tests/test_app.py`. New deps: `fastapi`, `uvicorn`, `python-multipart`, and `httpx` (dev).
- **How it works:** `POST /api/runs` saves the PDF and photos to `runs/<date-time>/inputs/`, writes `status.json` and queues the run on a one-worker thread pool, so runs go one at a time. `GET /api/runs` lists every folder in `runs/` (CLI runs too, from `results.json`); `GET /api/runs/<id>` has the full progress. `/runs/<id>/...` serves each run folder. It binds to 127.0.0.1 only, with no login.
- **On startup,** a run whose `status.json` says queued or running is rewritten as failed ("interrupted: the app stopped"). A `status.json` cut off by a kill mid-write is skipped, and the run drops out of the list.
- **Trust boundary:** the photo names are reduced to a base name, odd characters become `_`, Windows device names (`CON`, `NUL.tar.jpg`, `COM1`...) get a `_` prefix, duplicates get `_2`. Only `.jpg .jpeg .png .heic .heif` are kept. The PDF is always saved as `report.pdf`. Run ids are never turned into paths. A POST or GET with a foreign `Origin` header is refused (403). The verifier found that traversal names and `/runs/..%2F.env` fail, and that no key or absolute path is in `status.json`, `results.json` or `report.html`.
- **Fixed by the verifier:** the `con .jpg` and `nul.tar.jpg` device names, a `status.json` cut off by a kill stopping the app from starting, no-photo uploads getting a 422 instead of the clear message, cross-site POSTs, and "Uploading..." text in the page.
- **Real run through the app** (the PDF + `set_1`, dinov2, `first`, verdicts on, the upload sent as the page sends it): 26 verdict calls, 81 seconds, `report.html` and all 505 images served. Matching was 25 of 26 right (`b4a5ba39`, a worse edit, fell below the dinov2 cutoff) and one decoy (`2747ab96`) got through as `cant_tell`; the other decoy was "no match". Verdicts: **17 of 25** right, against 18 of 25 in milestone 1. Worse 7 of 7, same 8 of 9, repaired 2 of 9 (7 called "same"). The one-call difference is run-to-run noise. The subtle repaired edits are still where it fails.
- **Edge runs:** a folder with a corrupt `._x.jpg`, a cut-off `cut.jpg`, a `.DS_Store`, a PNG with no date and nested duplicate names went through: the two bad files are set aside as "can't read", the PNG as "needs a date", `.DS_Store` is skipped, duplicates are `name_2`. A PDF with no date and no report date shows as failed with its message.
- **Known limits, now fixed (2026-11-30):** upload limit of 4 GB (`max_body_size`, 413) and 5000 photos (`form_limits`); `Host` must be `127.0.0.1` or `localhost` (with the port), else 403 (`[::1]`, other cases and a missing Host are refused too); the page resumes the full progress log after a reload, and a click on a run shows its log; `status.json` is written atomically; macOS `._*` files are skipped at upload (so the dot-drop in the name no longer matters).
- **UI checked in a real browser (Edge through Playwright, 2026-11-30):** upload of the PDF and `set_1` folder, progress, reload mid-run, finished run, `report.html` (507 images, 0 broken), the no-PDF, no-photo and no-date errors all worked. Fixed: the log box showed the oldest lines, not the newest; `/favicon.ico` gave a 404. Left (cosmetic): a missing PDF shows only the browser's own "Please select a file" bubble; the report has no link back to the runs list; the form keeps its files after a start; the report's "no new photo" list includes the PDF's logos. (The first three are fixed in the redesign below, and the logos by the new reader.)

### Milestone 3: done (2026-11-30)

Test 1 is built, run and checked. `uv run pytest -q` passes (35 tests). The harness is `scripts/test1.py` (its scoring functions are tested in `tests/test_test1.py`); results are in `results/test1/` (`summary.md`, `per_photo.csv`, `calibration.csv`, `negatives.txt`). Everything slow is cached in `runs/test1_cache/` (gitignored), so a re-run reads the caches, makes no API call, takes about 5 seconds and writes identical files. The rules in "Test 1 rules" below were followed unchanged.

**Setup, as the rules say:** gallery = the 453 report photos the reader finds in the Meridian PDF, in 227 near-duplicate groups (largest 4). Calibration = 84 `set_1` photos (aligned, mild, hard; 78 real, 6 decoys) + 20 negatives. Scored = 162 photos (`set_2` and `set_3` of all three levels; 156 real, 6 decoys). Dates are ignored.

**Step 1: embedders** (scored photos; top-1 and top-5 over the real photos, "with cutoff" over all photos including decoys)

| group | embedder | top-1 | top-5 | right with cutoff |
|---|---|---|---|---|
| mild+hard (108) | clip | 77/104 (74.0%) | 95/104 (91.3%) | 69/108 (63.9%) |
| mild+hard (108) | dinov2 | 95/104 (91.3%) | 101/104 (97.1%) | 86/108 (79.6%) |
| mild+hard (108) | **megaloc** | **104/104 (100%)** | **104/104 (100%)** | **105/108 (97.2%)** |
| aligned (54) | clip | 50/52 (96.2%) | 51/52 (98.1%) | 43/54 (79.6%) |
| aligned (54) | dinov2 | 48/52 (92.3%) | 52/52 (100%) | 44/54 (81.5%) |
| aligned (54) | megaloc | 52/52 (100%) | 52/52 (100%) | 54/54 (100%) |

**Best embedder: MegaLoc** (top-5 on scored mild+hard: 104 of 104; dinov2 101, clip 95).

**Step 2: pickers on MegaLoc's top 5** (right picks, decoys included; the first choice uses MegaLoc's cutoff)

| group | photos | first choice | LightGlue | VLM (Luna) |
|---|---|---|---|---|
| aligned | 54 | 54 (100%) | 50 (92.6%) | 52 (96.3%) |
| mild | 54 | 53 (98.1%) | 44 (81.5%) | 54 (100%) |
| hard | 54 | 52 (96.3%) | 39 (72.2%) | 50 (92.6%) |
| **mild+hard** | 108 | **105 (97.2%)** | 83 (76.9%) | 104 (96.3%) |
| all scored | 162 | 159 (98.1%) | 133 (82.1%) | 156 (96.3%) |

**Pass rule** (scored mild+hard): the first choice has 97.2%, at least 90% and no more than 5 points behind the VLM's 96.3% (threshold 91.3%), so it passes. LightGlue has 76.9% and fails. **Winner: the first choice, with MegaLoc, no VLM for matching.** The pipeline defaults are now `megaloc` and `first` (CLI, `rewalk/pipeline.py`, `rewalk/match.py`, the app's form and the page's drop-down).

**Cutoffs** (set on the 104 calibration photos by the rule: most right picks, midpoint of the tied range): first choice, cosine of the top 1: clip 0.7796, dinov2 0.6503, **megaloc 0.1889**; LightGlue on MegaLoc's top 5: **21 inliers** after RANSAC. They are in `rewalk/match.py`. The VLM has no cutoff.

**VLM cost:** 162 calls, 258,073 input and 87,673 output tokens (about 1,600 in and 540 out per call), 940 s in all (5.8 s per call). The first choice and the cutoff cost nothing per photo. A CLI run on the Meridian PDF and `data/test_set_v3/hard/set_2` (27 photos, `--no-verdict`, the new defaults) took 21 s: 25 photos replaced a report photo, 2 had no match. All 25 replaced the right photo; the 2 are the decoy and the roof photo below.

**Caveat: the test photos are AI-edited copies** of the report photos (plus AI re-shoots at 15 and 30 degrees), likely easier to match than real field photos. These numbers say "a free matcher is enough on this set"; they don't promise the same on real new photos. The write-up must say so.

**Audit by the verifier (2026-11-30).** All numbers above were recomputed by an independent script from `per_photo.csv` and the two answer keys and match the harness exactly (every table cell, the top-1 and top-5 rows, the pass rule, the three cutoffs, and the VLM token and time totals from the cache). No bug was found and no Test 1 number changed.

- **Near-duplicate groups.** The 453 gallery photos are 227 groups because the PDF shows nearly every photo twice: once as the report photo (about 307x230) and once more as a 300x300 appendix thumbnail (stretched). In 216 of the 217 multi-photo groups every pair has thumbnail correlation of 0.995 or more (most 1.000). The groups of 3 and 4 are one picture used on several pages. A contact-sheet check of 37 groups (33 from sheets and 4 of the 6 groups of 3 or 4 at larger size) found each a true match. Two of those larger groups (`p044_2`, `p065_2`, `p162_2`, `p171_3` and `p045_1`, `p058_2`, `p163_3`, `p167_2`) carry different date stamps (1/9/18 and 1/10/18) on the same view, so "same picture" there means "same view"; no answer key points at them. **One false merge:** `p018_1` and `p019_1` (correlation 0.957) are two different pie charts, so the true count is 228 groups. They are not photos and no answer-key photo points to them, so no score is touched. Every real key photo has an exact `source_sha256` match in the gallery (150 with one, the 6 `also_matches` photos with two), and every credited set is 2 pictures (the 307x230 copy and its 300x300 copy), or 4 for the `also_matches` item.
- **Reliance on group credit.** About half of all right picks are the other copy of the right picture, not the exact file the key points to: 75 of 153 right first-choice picks and 80 of 152 right VLM picks. This is correct (it is the same picture), but the headline depends on it. Scored with the exact file only, mild+hard would be 57% for the first choice and LightGlue and 51% for the VLM.
- **Calibration and scored photos share items.** No file is in both, but all 26 report photos appear in `set_1`, `set_2` and `set_3` (one edit type each), and the aligned, mild and hard photos of one item come from one base photo. So the cutoffs were set on the same 26 scenes they are scored on, and the 156 real scored photos are really 26 scenes. Only the 20 negatives (other buildings) and the 6 decoys test the cutoff on pictures of other places.
- **Cutoff margin (MegaLoc, first choice) is thin on the scored photos.**
  - Calibration: the highest decoy or negative scores 0.1452 and the lowest correct real photo 0.2326, a gap of 0.088 with the cutoff in the middle (0.1889). 78 of 78 real top-1 are correct and all 26 decoys and negatives are rejected.
  - Scored: the highest decoy is 0.1491 (6 decoys) and the lowest correct real photos are 0.1440, 0.1464 and 0.1551. **The two ranges overlap**: no cutoff separates them. The three real photos below the 0.1889 cutoff are the 3 first-choice misses, all of the roof item `B3011-02` (`mild set_2/151bf9f9` worse, `hard set_2/f757220c` worse, `hard set_3/db4641e5` repaired; the roof is changed a lot, so it matches weakly). A cutoff picked after seeing the scored photos (about 0.15) would give 2 misses, not 3, so the calibrated cutoff got no unfair help. The decoy test is small: 4 decoys in mild+hard, 6 in all scored.
  - LightGlue: the highest decoy or negative reaches 24 inliers in calibration (a wrong photo can score 24) and the lowest correct real photo has 11. Scored decoys max at 11, and 22 of 156 real photos have no candidate at or above 21. The two ranges overlap, which is why it loses.
- **Pass-rule margin.** The first choice and the VLM are 1 photo apart (105 vs 104 of 108). Wilson 95% intervals are about 92 to 99% and 91 to 98%, on only 26 scenes. "Both pass" is solid (both are far above 90%); "the first choice beats the VLM" is not.
- **VLM misses (4 in mild+hard, 6 in all).** The VLM followed the first choice almost always (it chose candidate 1 in 142 of 162 calls; the candidates are shown in MegaLoc's rank order, so it is not independent of MegaLoc). Four of its misses are real photos where it picked a different report photo of the same place: `hard set_2/249e7d2a`, `hard set_3/dcd83601` and aligned `set_3/9af86519` all picked `p159_2` (the same facade of item `G2041-03_1` from another angle, with a chain-link fence like the edited image), and `hard set_2/cd76a56d` picked `p135_3` (another shot of the same ramp and slab). Under the rule they are wrong, but a person could call them defensible. The other 2 misses are decoys (road cracks) matched to `p023_1` and `p136_1`; those are truly wrong.
- **`also_matches`: not a scoring bug.** The key credits both `G2041-03_1` and `B2011-02_2` (the same picture filed under two items) with both of their copies, 4 report ids in all (`p030_2;p141_1;p156_1;p206_2`), and the harness did exactly that. On the 6 photos of that item the first choice and LightGlue were right 6 of 6 and the VLM 3 of 6. The VLM's `p159_2` is a different picture, so `set_3/9af86519` is wrong by the rule.
- **Negatives.** The 20 (seed 0) are all real outdoor photos from `lyles_crouch_2021`, `transportation_2021`, `barrett_2021`, `jh_johnson_2018`, `mpd4d_2014`, `mpd5d_2014`, `gw_middle_2021` and `one_judiciary_2014`: none from Meridian or Payne, none a map or a drawing. Their best thumbnail correlation to any Meridian photo is 0.72, so none is a near-duplicate. Notes: `transportation_2021/key-01_1` is a close-up of roof flashing, `jh_johnson_2018/B2021-01_2` is two stacked photos in one image, and the pool includes police-station, courthouse and transport reports, not only schools.
- **Leakage.** None found. The picks come only from embeddings, LightGlue counts and the VLM's answer; the answer-key columns are read to build the acceptable sets and the output rows, and are used only to score (and to set cutoffs on the calibration photos, as the rules say). The VLM gets only the generic prompt in `rewalk/match.py` and the images (the new photo, then the five candidates); no file name, item id, edit type or edit prompt is sent. Overlap checks: no photo is in both calibration and scored; every scored key photo appears exactly once in `per_photo.csv` (162); decoys count right only for "no match"; Payne and Meridian are not among the negatives.
- **Small code change checked:** `lightglue_inliers` catches `cv2.error` from `findFundamentalMat` and counts the pair as 0 inliers. This is fine (a degenerate match set has no model, so no inliers, the same as the `len(m) < 8` case) and it changed no Test 1 number.
- **Still open (small):** `notebooks/pipeline.ipynb` and `scripts/build_pipeline_notebook.py` still use `dinov2` in their examples and hold older code; rebuild the notebook if you use it. `tests/test_test1.py` covers the scoring functions, not the whole script.

### Milestone 4: done (2026-11-30)

Test 2 is built, run and checked. `uv run pytest -q` passes (41 tests). The harness is `scripts/test2.py` (its scoring functions and call budget are tested in `tests/test_test2.py`); results are in `results/test2/` (`summary.md`, `per_photo.csv`, `wrong_photo.csv`). Everything slow is cached in `runs/test2/` (gitignored), so a re-run reads the caches, makes no API call, takes about 4 seconds and writes identical files. The rules in "Test 2 rules" below were followed unchanged.

**Model: gpt-6-luna** (Global, short context: $0.10 in and $0.50 out per 1M tokens). Test 1's VLM picker ran on gpt-5.6-luna, so the two tests used different Luna versions. Matcher: MegaLoc, first choice, cutoff 0.1889 (Test 1). 246 photos (234 real, 12 decoys) in 9 sets, 3 runs each, 849 API calls in all (693 verdicts and 156 wrong-photo calls), 0 failed, 0 retries, under the cap of 950. All calls were made on one day (about 8 minutes, 8 at a time).

**Matching** (set_2 and set_3): 159 of 162 right (aligned 54/54, mild 53/54, hard 52/54); all 6 decoys rejected (all 12 over the 9 sets). The 3 misses are the same roof photos as in Test 1 (`B3011-02`, below the cutoff, so "no match"). No photo was set aside by the date check.

**Verdicts** (231 real photos with a right match; mean of 3 runs, with the lowest and highest run in brackets; "always same" is the baseline)

| level | photos | always same | accuracy | balanced accuracy |
|---|---|---|---|---|
| aligned | 78 | 33.3% | 82.5% (80.8 to 83.3) | 82.5% |
| mild | 77 | 33.8% | 80.1% (79.2 to 80.5) | 80.2% |
| hard | 76 | 34.2% | 75.4% (72.4 to 81.6) | 75.4% |
| **all** | 231 | 33.8% | **79.4%** (77.5 to 81.8) | **79.4%** |

| edit | aligned | mild | hard | all |
|---|---|---|---|---|
| same | 94.9% | 91.0% | 78.2% | 88.0% |
| worse | 96.2% | 90.7% | 93.3% | 93.4% |
| repaired | 56.4% | 59.0% | 54.7% | 56.7% |

Repaired is mostly called "same" (pooled over the 3 runs: 32 of 78 aligned, 32 of 78 mild, 33 of 75 hard). `cant_tell` was never used on a matched photo and no call failed. End to end (all 246 photos, decoys included): 79.4% (aligned 83.3, mild 80.1, hard 74.8).

**Consistency:** all 3 runs give the same verdict on 88.3% of the photos (aligned 93.6, mild 85.7, hard 85.5); the majority verdict is right on 79.7% (one 3-way split, on a hard photo). 27 of 231 photos changed verdict between runs, and no two answers are identical (the reasons and the token and second records all differ), so the 3 runs are 3 real sets of calls.

**Wrong-photo check** (156 real photos in set_2 and set_3, each given the most similar wrong report photo; the rule's number): **noticed on 54 of 156 (34.6%)** (aligned 34.6, mild 30.8, hard 38.5); `same_item` was yes 103, no 43, unsure 10. By edit: same 25.5%, worse 44.4%, repaired 33.3%. The number is low mostly because the "wrong" photo is often not wrong. The verifier looked at all 156 pairs (new photo, the given photo, the right photo):
- Luna said "yes" on 103. Of those, 1 is truly a different element (a side door given for the main arched door `B2031-01`), 88 are the same element or wall, or overlapping content, from another angle (the same playground, the same turret window, the same entrance from the side, and so on, so "yes" is defensible), and 14 are unclear (a different roof, ramp or slab of the same building, and the cracked ramp `G2031-02` against another cracked-paving photo).
- Luna said "no" or "unsure" on 53, and "yes" with `cant_tell` on 1. Of these 54: 35 truly different, 7 the same element, 12 unclear.
- **Secondary reading (not the rule's number):** on the 36 truly different pairs Luna noticed 35 (97.2%). Counting the 26 unclear pairs as different too, it noticed 47 of 62 (75.8%). On the 94 same-element pairs it noticed only 7 (7.4%). Only about a quarter of the 156 "wrong" photos are truly different, so this check mostly shows that Luna can tell two views of one thing from two different things. One person judged the classes by eye, so the split is approximate. The rule's number stays 34.6%.

**Cost and time** (the recorded usage of the call that gave each answer): per verdict call 1,345 tokens in, 168 out, $0.00022 and 4.3 s. A full report of 26 items is about 35,000 in and 4,400 out, **$0.0057 and about 111 s** one call after another, which is 1 part in about 1.8 million of the roughly $10,000 a new assessment costs. Matching is local and costs nothing per photo (matching the 9 sets took 145 s). The whole test cost $0.196 (1,141,372 tokens in, 164,494 out): the verdict runs $0.152 and the wrong-photo check $0.045.

**The 35 photos wrong in all 3 runs** (of 231; the verifier looked at each old and new pair):
- **18 visible but missed.** 6 are on `G2041-03` (3 worse: the fence is collapsed; 3 repaired: a new chain-link gate). That picture is also filed under `B2011-02`, and the matcher picks the report photo on that page, whose text says "Exterior Brick Wall - New Addition, Good". Luna answers about the brick wall ("same brick addition, no change") and ignores the fence and gate. This comes from the page text the pipeline sends, not from what Luna sees. The other 12: `G2041-04` worse (a bent fence, 1), `G2022-01` repaired (fresh asphalt and lines, 2), and moderate refinishing or cleaning on `B2031-01` (3) and `B2031-02` (3) (doors) and `B2021-02` (3) (windows).
- **13 too subtle to see.** All repaired: `B2011-02` (3), `B2011-03` (2), `B2021-01` (3), `B2022-01` (3), `G2031-01` (1), `G2041-02` (1). This agrees with the earlier note that `B2021-01`, `G2041-02` and `G2031-01` are subtle.
- **4 wrong the other way,** where the AI edit changed the scene: `G2031-01` aligned "same" called worse (the pavers look more worn), `B2032-01` and `B3011-02` hard "same" called repaired and worse, and `B3011-01` aligned repaired called worse or same.
- **The hard level and the camera move:** hard "same" is 78.2% against 94.9% aligned. In the 9 hard "same" photos that were ever called worse or repaired, Luna's reasons name real differences that the AI re-shoot made: a door sign removed, a window with a different pane layout, a straighter fence, more staining on pavers, more cracks. So part of the drop at the hard level is the AI move adding visible changes, not model error.

**Checks by the verifier** (0 API calls): (1) The harness gives `verdict.get_verdict` the same input as the pipeline. For two sets, the prompt text and the downscaled old and new images matched call for call against a real `pipeline.run` (the old image is the saved report photo file, the new image comes from `photos.load_image`, and the text is the page text joined and cut at 4000 characters; the longest text is 1,178, so the cap never bites; `llm.data_url` does the downscaling in both). (2) The 3 runs are cached under `run_<k>/<set>/verdicts.json`, so each run has its own calls. (3) An independent script recomputed every number above from `per_photo.csv`, `wrong_photo.csv` and the two answer keys (it also re-derived "right match" from file hashes and thumbnails) and matched the harness exactly. (4) `llm.MAX_RETRIES` defaults to 5, as before; only `scripts/test2.py` sets it to 0, so that it can count each call. No bug was found and no number changed.

**Caveats**
- The new photos are AI-edited copies of 26 report photos (and AI re-shoots at 15 and 30 degrees), so the 231 scored photos are really 26 scenes, and they may be easier than field photos. The verdict test also depends on how visible each AI edit is.
- Repaired edits are often subtle (13 of the 35 photos wrong in all runs are too subtle to see), so 56.7% on repaired is partly a limit of the test photos, not only of the model.
- The 3 runs share one matching run (it is deterministic) and all ran on one day, so the run-to-run spread is for one model version.
- A report photo filed under two items (`G2041-03` and `B2011-02`) can carry only one page's text, and the verdict follows that text.
- Test 1 and Test 2 used different Luna versions (gpt-5.6-luna and gpt-6-luna).
- The wrong-photo number follows the rule; its secondary reading rests on one person's classes.

### Test 1b: done (2026-12-01)

Test 1b is built, run and checked. `uv run pytest -q` passes. The harness is `scripts/test1b.py` (it reuses the scoring and answer-key code of `scripts/test1.py`; its own functions are tested in `tests/test_test1b.py`); results are in `results/test1b/` (`summary.md` with all the tables, `per_photo.csv`, `calibration.csv`, `distractors.txt`). Everything slow is cached in `runs/test1b_cache/` (gitignored), so a re-run (`uv run python scripts/test1b.py`, no flag) reads the caches, makes no call and writes byte-identical files. The rules in "Test 1b rules" below were followed unchanged.

**Setup, as the rules say:** new reader (`near_dup=True`). Gallery "Meridian" = 225 photos; gallery "Meridian + distractors" (decides) = 225 + 701 = **926**. The 8 distractor PDFs gave 722 photos; 21 were removed as the twin of one of the 20 negatives (same hash or 32x24 correlation above 0.95). Payne is left out. Calibration = 84 `set_1` photos + the same 20 negatives; scored = 162 (156 real, 6 decoys; 108 are mild+hard, 104 real and 4 decoys). Dates ignored. New: SigLIP 2 (`google/siglip2-so400m-patch14-384`) and a local Qwen3.5 4B picker (Ollama, thinking off). The 95% intervals are bootstrap intervals over scenes (26 report items; each decoy alone), 2000 draws, seed 0; the 156 real photos are only 26 scenes, so the intervals are wide.

**Step 1: embedders** (scored mild+hard, distractor gallery; top-1 and top-5 over the 104 real photos, "with cutoff" over all 108)

| embedder | cutoff (Meridian / + distractors) | top-1 | top-5 | right with cutoff | AUROC (scored, + distractors) |
|---|---|---|---|---|---|
| clip | 0.8113 / 0.7247 | 67/104 (64.4%; 51.0 to 76.9) | 92/104 (88.5%; 76.9 to 98.1) | 66/108 (61.1%) | 0.696 |
| dinov2 | 0.5858 / 0.7158 | 87/104 (83.7%; 73.1 to 92.3) | 101/104 (97.1%; 92.3 to 100) | 65/108 (60.2%) | 0.916 |
| **megaloc** | 0.1889 / 0.2801 | **104/104 (100%)** | **104/104 (100%)** | 97/108 (89.8%) | 0.993 |
| siglip2 | 0.7448 / 0.7357 | 84/104 (80.8%; 68.3 to 91.3) | 100/104 (96.2%; 90.4 to 100) | 82/108 (75.9%) | 0.773 |

On the 225-photo Meridian gallery alone MegaLoc is also 104/104 and 104/104, with 105/108 right with the cutoff (clip 76, dinov2 93, siglip2 89 top-1). The distractors cost the weaker embedders 5 to 9 top-1 photos and a lot of cutoff quality; MegaLoc's ranking did not change. SigLIP 2 does not beat DINOv2 here and is a poor "no match" detector (AUROC 0.45 over all 266 photos, 0.77 on the scored ones). **Best embedder: MegaLoc** (top-5 104; dinov2 101, siglip2 100, clip 92).

**Step 2: pickers on MegaLoc's top 5, distractor gallery** (right picks, decoys included, 95% interval in brackets)

| group | photos | first choice | LightGlue | Luna (gpt-6-luna) | Qwen3.5 4B (the rule's number) |
|---|---|---|---|---|---|
| aligned | 54 | 53 (98.1%) | 50 (92.6%) | 51 (94.4%) | 0 |
| mild | 54 | 52 (96.3%) | 39 (72.2%) | 53 (98.1%) | 0 |
| hard | 54 | 45 (83.3%) | 32 (59.3%) | 49 (90.7%) | 0 |
| **mild+hard** | 108 | **97 (89.8%; 80.2 to 97.1)** | 71 (65.7%; 54.1 to 76.6) | **102 (94.4%; 89.2 to 98.3)** | **0 (0%)** |
| all scored | 162 | 150 (92.6%) | 121 (74.7%) | 153 (94.4%) | 0 |

Cutoffs: first choice 0.2801 (the Meridian-only gallery gave 0.1889); LightGlue 22 inliers.

**Pass rule** (scored mild+hard, distractor gallery): Luna 94.4%, so a free option needs at least 90% and at least 89.4%. **The first choice has 89.8% and fails by 0.2 points (one more right photo would pass).** LightGlue has 65.7% and fails. **Winner under the rule: Luna.** Qwen 4B is 0 of 108 under the rule (see "Qwen prompt finding"); it does not change the rule. The pipeline defaults were not changed (see Next steps).

**Luna cost:** 162 calls (no retries, 0 invalid), **258,185 input and 34,440 output tokens = $0.043** at $0.10 in and $0.50 out per 1M (about $0.00027 per photo), 570 s (3.5 s per call), under the cap of 200. Qwen: 205,446 in and 1,460 out tokens, 478 s (3.0 s per call), free. **Time and memory** (model load included): embedding the 926-photo gallery took clip 20 s, dinov2 5 s, megaloc 11 s, siglip2 55 s; per query photo 0.02 to 0.08 s; peak GPU clip 1.9 GB, dinov2 0.5 GB, megaloc 1.2 GB, siglip2 5.0 GB. LightGlue (DISK) 61 s for 1330 pairs (0.23 s per photo), 3.0 GB. Ollama reports Qwen3.5 4B at 3.2 GB, all in GPU (context 16384).

**Audit by the verifier (2026-12-01).**
- **Re-run and tests:** `uv run pytest -q` passes (91 tests). `uv run python scripts/test1b.py` (no flag) made no call (the two VLM caches were byte-identical before and after) and left `results/test1b` byte-identical; `git status` shows `results/test1` and `results/test2` untouched. The rules section is unchanged since the commit that fixed it (`ae31b5f`).
- **Recomputed independently** (a separate script from the answer keys, the embedding, LightGlue and VLM caches, not from the harness code): all 4 embedders' top-1, top-5 and right-with-cutoff for both galleries (by level and all scored), all 8 cutoffs (to 4 decimals) and the LightGlue cutoff 22, the acceptable sets (they equal the hash-derived ones for all 156 real photos), the 8 AUROC rows (all three splits), the best-embedder rule, every picker count by level and edit type, the pass rule, the bootstrap intervals (first choice, LightGlue, Luna, answer-1 Qwen, and the clip, dinov2, siglip2 rows; identical to the decimal), Luna's tokens and dollars ($0.0430). Every number matches the harness. No bug found, no number changed.
- **Rules followed:** gallery = 225 + the 8 PDFs (no Payne); a distractor is removed only for a hash or correlation twin of a negative; acceptable sets from `source_sha256s` and `also_matches`; cutoff on the 104 calibration photos; best embedder by top-5, then top-1, then AUROC; pickers on the distractor top 5; `VLM_PROMPT` and schema are unchanged from Test 1 (no diff in `rewalk/match.py`); a second try for an invalid answer, then "no match" (never happened); pass rule on the distractor gallery; call cap 200 counted in the harness. The deployment is `gpt-6-luna` (same as Test 2). Leakage: none found; the key is used to score and to set cutoffs on calibration only, the VLMs get only the images and the generic prompt.
- **Why the first choice drops to 89.8% (the negatives confound).** MegaLoc's top 1 is right on 104 of 104 real mild+hard photos, so every first-choice miss (11 photos, 12 with the aligned one) is a correct top 1 that falls under the cutoff: the cutoff (0.2801) is the only cause. It is set on 84 real or decoy photos and 20 negatives, and the calibration rule picks the single cutoff with the most right picks, here inside a tied range of only 0.2783 to 0.2819. The scores of the 12 right top-1 photos under it (11 in mild+hard, plus aligned `d63b5fef` at 0.2199) are 0.1440, 0.1464, 0.1546, 0.1922, 0.2199, 0.2387, 0.2422, 0.2497, 0.2669, 0.2724, 0.2735 and 0.2797 (in `per_photo.csv`: `dist_megaloc_top1_ok` True and `dist_megaloc_right_with_cutoff` False). Cause: **16 of the 20 negatives come from the 8 PDFs that supply the distractors** (the other 4 find a photo of a different PDF, one of them Meridian), so a negative's top 1 is often another photo of its own building or element, which scores high. In the Meridian gallery the highest negative scores 0.12; in the distractor gallery the 20 negatives score (sorted) 0.358, 0.278, 0.266, 0.262, 0.244, 0.229, 0.204, 0.202, 0.202, 0.186, 0.160, 0.160, 0.158, 0.153, 0.138, 0.132, 0.123, 0.122, 0.109, 0.104. A contact sheet of the 20 pairs (negative | its top 1), looked at by eye: **4 are the same element or facade from another view** (`mpd5d B2011-02_1` and the cover photo `mpd5d p001_2`; `jh_johnson B2011-04_1` and `p022_2`, the same concrete wall with the same date stamp; `mpd4d B2011-01_3` and the cover `mpd4d p001_2`; `lyles_crouch photo-05_1` and `p018_3`, the same elevation from across the street); **2 are probably the same element** (`transportation key-01_1` and `p007_3`, the same brick wall and base; `jh_johnson B3011-01_1` and `p105_1`, the same roof from the air); **6 are the same building but a different element** (`one_judiciary G2056-01_1`, the highest, a planter and the stairs of the same plaza; `gw_middle photo-02_1`; `lyles_crouch photo-03_1`, `photo-52_1`; `jh_johnson B3021-01_1`, `B2032-01_2`); 8 are unrelated. So some "no match" examples have a real match in the gallery, and the rule counts them as "must be rejected"; the 6 same-element cases score 0.202 to 0.278, so they push the cutoff up to 0.2801. On the calibration photos that cutoff gets 101 of 104 right: it rejects the 2 real photos at 0.2326 and 0.2606 and keeps the one negative at 0.358 (`one_judiciary G2056-01_1`).
- **Secondary reading, not the rule's number** (my judgement of "same element", made after seeing the results; the rule's 89.8% and its winner stand): with the 4 clear same-element negatives left out of calibration, the cutoff would be 0.2183 and the first choice would be **104/108 (96.3%)** on scored mild+hard (158/162 over all scored), 2 photos ahead of Luna's 102, so it would pass. With the 6 (clear and probable) left out: the same cutoff, the same 104/108. With all 20 negatives left out: cutoff 0.2011, 104/108. Leaving out only one negative changes nothing (cutoff 0.2801). The 4 photos still lost are the roof `B3011-02` ones (3) and `hard set_2/48f825ea` (0.1922), which no cutoff that keeps the decoys out can recover (the highest scored decoy is 0.196). Caution: at 0.2183 the scored decoys are still rejected (6 of 6, highest 0.196, a margin of 0.022), but 6 of the 20 negatives score above it and would be matched: the 4 judged same-element, and also the planter and stairs (`one_judiciary G2056-01_1`, 0.358, a different element) and the brick wall (`transportation key-01_1`, probably the same element). The test cannot say which cutoff is right for field photos. In the Meridian-only gallery (cutoff 0.1889) the first choice is 105/108.
- **Luna's 6 misses on mild+hard** (images checked): 2 decoys (`hard set_2/48ebcd27`, a blue door by a brick wall, matched `jh_johnson p017_1`, a similar blue door and brick; `hard set_3/962ec94d`, cracked asphalt, matched steps `jh_johnson p042_1`); 4 real photos. Defensible: `hard set_2/cd76a56d` (picked `p135_1`, the same slab and ramp as the key's `p135_2`; the first choice also misses it, below the cutoff), and the decoy `48ebcd27` (a near-identical door and wall). Truly wrong: `962ec94d`; `hard set_2/8905b3fb` (`p028_3` instead of `p034_2`, the same brick wall but the other view), `mild set_3/ba561f26` and `hard set_3/ec270f2b` (`p030_1` and `p031_1`, the same courtyard, but the key's `p036_2` clearly shows the same window and dark glass wall). Luna answered "1" in 154 of 162 calls.
- **The first choice's 11 misses** (images checked): all are the right top 1 below the cutoff, so none is a wrong match: 4 of the 11 are the roof `B3011-02` (`mild set_2/151bf9f9` 0.144, `hard set_2/f757220c` 0.146, `mild set_3/ef504e31` 0.239, `hard set_3/db4641e5` 0.155; the edit changes the roof a lot; the aligned `d63b5fef`, 0.220, is the 12th miss over all scored), 2 the brick sidewalk `p134_1` (`hard set_2/2571a3bb` 0.274, `hard set_3/bba92cdc` 0.242), 2 the door corner `p039_2` (0.250, 0.280), `hard set_2/48f825ea` (0.192, the metal panel wall `p031_2`), `hard set_3/27e363e7` (0.272, the parked car `p133_1`) and `hard set_2/cd76a56d` (0.267). Luna rescues 10 of the 11 (it fails only `cd76a56d`); the first choice is right on 5 photos where Luna is wrong (2 decoys and 3 real), so the net is 5 photos (10 against 5 discordant pairs, p about 0.3, not significant).
- **Qwen prompt finding.** Under the rule Qwen3.5 4B scores 0 of 108, and it is not a harness bug: the harness maps Luna's and Qwen's answers with the same code (`tops[answer - 1]`, 0 = no match), both get the same five images in the same order after the new photo and the same `VLM_PROMPT` and schema. The right candidate is rank 1 on all 156 real scored photos, so the right answer is "1" every time. Luna said "1" in 154 of 162 calls (151 of them right). Qwen said 2 in 100, 3 in 40, 4 in 6, 5 in 16 and **never 1 or 0**. The prompt calls the new photo "Image 1" and the candidates "Images 2 to 6, numbered 1 to 5"; Qwen mostly answers the image number. Read as "answer minus 1" (a diagnostic only, not the rule's number) it gets 72/108 (66.7%; 54.1 to 77.8), so even then it is behind the others, and its 62 answers of 3 to 5 are wrong either way. No call was invalid and none was retried, temperature 0. The rule says the prompt stays as it is, so 0% stands. A fair local-VLM test needs a clearer prompt (see Next steps).
- **Caveats.** The test photos are AI-edited copies of 26 report photos, so everything rests on 26 scenes (the first choice's 80.2 to 97.1 and Luna's 89.2 to 98.3 overlap heavily); the cutoffs and the scored photos share scenes; the 20 negatives are from the same PDFs as the distractors (above); Luna's decoy results got worse with distractors (2 of 4 mild+hard decoys matched to a distractor; in Test 1 also 2 of 6). Luna's calls use the model's default settings, Qwen's use temperature 0; Luna is a different version here than in Test 1 (`gpt-6-luna` vs `gpt-5.6-luna`), so the two Luna results are not the same model. The numbers of the secondary reading were not fixed in advance.

### Test 1f: done (2026-12-01)

Rules: "Test 1f rules" below, followed unchanged (the section is as committed in `267ffdb`). Harness: `scripts/test1f.py` (it reuses the galleries, scoring and answer keys of Test 1 and Test 1b by import; tests in `tests/test_test1f.py`; `scripts/test1.py` got a `negative_pool()` that `choose_negatives()` now calls, so the 20 negatives are the same). Results: `results/test1f/` (`summary.md`, `negatives.csv`, `scored.csv`, `calibration.csv`, `new_negatives.txt`, `matched_negatives.png`). No API call, no Ollama. Test 1b's MegaLoc cache is reused; only the 40 new negatives were embedded (once, on the GPU, cached in `runs/test1f_cache/`, gitignored). A re-run (`uv run python scripts/test1f.py`) embeds nothing and writes identical files. `uv run pytest -q` passes (143 tests).

**Check against Test 1b** (own report left out switched off, the same 20 negatives): the code gives the cutoffs 0.2801 (distractor gallery) and 0.1889 (Meridian), 97/108 and 105/108 right, and all 162 scored photos come out right or wrong exactly as in `results/test1b/per_photo.csv`.

**Setup details.** A negative is matched without any photo of its own report (38 to 220 photos on the distractor gallery) and without any photo that is the same picture as it. No negative had a twin in another report, so only the own report mattered. The Meridian gallery does not change (no negative comes from Meridian), so its cutoff is still 0.1889.

**The new cutoff:** distractor gallery **0.2011** (Test 1b: 0.2801); Meridian gallery 0.1889. With the own report left out, the 20 calibration negatives score much lower: before, 0.358, 0.278, 0.266, 0.262, 0.244, 0.229, 0.204, 0.202, 0.202 (nine above 0.2); now 0.266, 0.160, 0.135, 0.128, ... (only the one at 0.266 above 0.2). This confirms the Test 1b finding: the high cutoff came from negatives that found another photo of their own building. (0.2011 is also the number of Test 1b's secondary reading with all 20 negatives left out of calibration.)

**Three cutoffs, Meridian + distractors (decides)** (right on the 108 mild+hard with the 95% scene interval; decoys are the 6 scored decoys)

| cutoff | right on 108 | right on all 162 | decoys matched (of 6) | new negatives matched (of 40) |
|---|---|---|---|---|
| 0.1889 (the app now) | 105/108 (97.2%; 91.2 to 100.0) | 158/162 | 1 | 3 |
| 0.2801 (Test 1b) | 97/108 (89.8%; 80.2 to 97.1) | 150/162 | 0 | 0 |
| **0.2011 (new)** | **104/108 (96.3%; 89.5 to 100.0)** | 158/162 | 0 | 1 |
| Luna (Test 1b) | 102/108 (94.4%; 89.2 to 98.3) | 153/162 | 4 | - |

On the Meridian gallery alone all of this is the same as for 0.1889 (the new cutoff is 0.1889): 105/108, 159/162, no decoy and no new negative matched; 0.2801 gets 97/108.

**The rule's result (the app's cutoff).** Of 0.1889 and 0.2011 on the distractor gallery, 0.2011 gets **197 of 202** (158 of the 162 scored photos and 39 of 40 new negatives rejected) and 0.1889 gets 195 (158 and 37). **So `CUTOFF["first"]["megaloc"]` in `rewalk/match.py` changes from 0.1889 to 0.2011**, as a separate commit after this one (not made in this step). The two cutoffs differ on 2 scored photos and 2 new negatives: 0.2011 loses the real photo `hard set_2/48f825ea` (score 0.1922, the right #1) and gains the aligned decoy `set_3/7b959804` (0.1959, rejected now), and it rejects two new negatives that 0.1889 matches (0.1946 and 0.1980). The three roof `B3011-02` photos (0.144, 0.146, 0.155) are lost at every cutoff. The calibration photos: 0.2011 and 0.1889 each get 103 of 104 right, 0.2801 gets 102.

**Negatives that get matched (distractor gallery, 4 of the 60; contact sheet `matched_negatives.png`, looked at by eye).**
- `transportation_2021/key-01_1` (calibration) and `barrett_2021/key-01_1` (new), score 0.2664 each, matched at 0.1889 and 0.2011: these are the same picture (a black pipe by a brick wall base) in two reports, and each finds the other report's `p007_3`, the same brick base from another angle. So these are real same-element matches that the rule counts as wrong. (0.2801 rejects all 60.)
- `mpd5d_2014/B2023-01_1` (new, 0.198, matched at 0.1889 only): glass entry doors; its #1 is `mpd4d_2014/p018_1`, another building's glass entrance with orange cones (a look-alike).
- `one_judiciary_2014/B2032-01_1` (new, 0.195, matched at 0.1889 only): a blue door in a wall; its #1 is `jh_johnson_2018/p027_1`, blue panels by a chain-link fence (a look-alike).

**Caveats.**
- **The margin is small:** 197 against 195, and it rests on two new negatives at 0.1946 and 0.1980, just under 0.2011, and one real photo at 0.1922 just under it too. Another 40 negatives could change it. The rule is followed as written.
- The new negative `barrett_2021/key-01_1` is the same picture as the calibration negative `transportation_2021/key-01_1`. The rule picks by path, so it stays in. It is wrong at both cutoffs, so the margin is the same without it.
- Leaving the own report out does not remove every same-element photo from the gallery (the key-01_1 pair above), and the new negatives are random photos of the 8 reports, key maps included, as in Test 1.
- The rule judges the distractor gallery. Test 1b's result (Luna wins its pass rule) stays as it was; for information, at 0.2011 the first choice's 96.3% would clear that rule's thresholds (at least 90%, within 5 points of Luna's 94.4%).
- Everything rests on 26 scenes of AI-edited copies; the cutoffs and the scored photos share scenes (the cutoff is set on `set_1`).

### Test 1e: done (2026-12-01)

Rules: "Test 1e rules" below, followed unchanged (thinking on, the reason first in the answer, one image per message, `Image 1:` / `Image 2:` labels for verdicts, `num_ctx` 32768, default sampling, one retry). Harness: `scripts/test1e.py` (tests in `tests/test_test1e.py`); `llm.ask_json` got optional `examples`, `think` and a `ContextFull` error (see the README; requests without the new options are byte-for-byte the old ones). Results: `results/test1e/` (`summary.md`, `picker_step1.csv`, `verdict_step1.csv`, `per_photo.csv`). No paid call. Setups: **T** = thinking on; **TE** = T plus one worked example.

**Examples used.** Picker: `hard/set_1/01505b03.jpg` (right photo p041_1 moved from A to C). Verdict: `mild/set_1/00cb1693.jpg` (repaired, report photo p168_4). **Fit check:** both models are 100% in GPU memory at `num_ctx` 32768 (Qwen 3.6 GB, Gemma 7.0 GB), Ollama accepted `think: true` for both, no fallback to 16384 was needed.

**Step 1: picker on 10 photos** (the first 10 of Test 1c's 20; passes at 5 of 10)

| model | setup | right of 10 | passes | s/call | tokens out/call |
|---|---|---|---|---|---|
| Qwen3.5 4B | T | 8 | yes | 65 | 8505 |
| Qwen3.5 4B | TE | 6 | yes | 84 | 10758 (1 call ran out of context) |
| Gemma 4 12B | T | 6 | yes | 29 | 1813 |
| Gemma 4 12B | TE | 5 | yes | 37 | 2359 |

**Caveat: "always A" scores 10 of 10 on these photos** (MegaLoc's rank 1 is the right photo for all 10, and A is rank 1). Qwen T answered A 8 times, Qwen TE 6, Gemma T 6 (and "none" twice), Gemma TE 5. So these scores look like "answers A most of the time", not like looking at the images. The example does not help (TE is not better than T for either model).

**Step 1: verdicts on 10 real photos of set_2 and set_3** (worth a full run at 7 of 10 and at most 1 behind Luna)

| model | setup | right of 10 | verdicts (same / worse / repaired / cant_tell) | s/call | tokens out/call | est. full Test 2 | worth it |
|---|---|---|---|---|---|---|---|
| Qwen3.5 4B | T | 7 | 2 / 5 / 3 / 0 | 52 | 6714 | 12.2 h | yes |
| Qwen3.5 4B | TE | 3 | 0 / 3 / 5 / 2 | 73 | 9354 | 17.1 h | no |
| Gemma 4 12B | T | 0 | 0 / 0 / 0 / 10 | 28 | 1807 | 6.6 h | no |
| Gemma 4 12B | TE | 7 | 3 / 4 / 2 / 1 | 14 | 743 | 3.2 h | yes |
| Luna (Test 2, run 1, same 10) | | 8 | | | | | |
| always "same" | | 4 | | | | | |

The 10 photos expect 6 worse and 4 same. 7 of 10 is within the noise of a 10-photo check (one photo is 10 points).

**Step 2: Gemma 4 12B with thinking (T), all 162 scored photos** (35 s per call, 2255 tokens out, 0 invalid answers, 0 ran out of context)

| picker | scored mild+hard | 95% interval (%) | all 162 scored |
|---|---|---|---|
| first choice (Test 1b) | 97/108 (89.8%) | 80.2 to 97.1 | 150/162 (92.6%) |
| Luna (Test 1b, old prompt, not re-run) | 102/108 (94.4%) | 89.2 to 98.3 | 153/162 (94.4%) |
| Gemma 4 12B, letters, thinking off (Test 1d) | 58/108 (53.7%) | 41.2 to 65.8 | 88/162 (54.3%) |
| Gemma 4 12B, letters, thinking on (Test 1e) | 59/108 (54.6%) | 43.1 to 66.7 | 89/162 (54.9%) |

Gemma's answers: A 88, B 20, C 12, D 17, E 1, none 24. Photo by photo against Test 1d on the 108 mild and hard photos: right in both 41, only with thinking 18, only without 17, wrong in both 32. Thinking changed about a third of the answers and net one photo.

**Qwen step 2 was not run.** The measured time was 83 s per call, so the remaining 144 photos would take about 3.3 h, over the rules' 3 h limit. About 18 Qwen T answers are cached, and the run resumes from them (`uv run python scripts/test1e.py`; it will make the calls, so check the time first).

**Speed.** Thinking is slow: Qwen 52 to 84 s per call (about 7000 to 11000 tokens out, thinking included) against 3 s without it in Test 1d; Gemma 14 to 37 s against 3 s. A full local Test 2 verdict run would be about 12 h for Qwen T and 3.2 h for Gemma TE (estimates from step 1).

**Why Gemma T answered `cant_tell` on all 10 verdicts.** Its `reason` is each time some form of "Image 2 is missing from the prompt". The verifier asked Gemma (one call) how many images it received in that exact layout: it said 1 and "none" for image 2. With two solid colour images the same layout works (2 of 2 seen), and the same holds for a small image and a large one when the large one comes first; when the small one comes first (like the old report photos, about 307 by 230 px, then a 1367 by 1024 new photo) both images were read as the large one. So with Ollama 0.40.18 Gemma 4 can lose a photo even with one image per message; the cause is probably image size order, not proven. In TE a similar call described the example's photos, not the real ones. So **Gemma's verdict numbers (0 of 10 and 7 of 10) are not a fair test**, and the 7 of 10 may come from the page text and the example, not from comparing photos. Qwen was not checked this way.

**Ollama restart.** The connection to Ollama dropped once during Gemma's step 2 (`RemoteDisconnected`). Ollama was restarted and the run resumed from the cache, so no answer was repeated. All models are stopped (`ollama ps` is empty).

**Conclusion.** Thinking and one example do not fix the local models. As pickers they stay far below the first choice (89.8%) and Luna (94.4%): Gemma with thinking picks 54.6%, the same as without, and both models' step 1 scores come from answering A. As verdict models, Qwen T 7 of 10 and Gemma TE 7 of 10 pass the 10-photo check, but 10 photos are too few to trust, Gemma cannot see both photos reliably, and a full run would take 3 to 12 hours. **The first choice stays the free default and Luna the verdict model.** What to do next is the user's choice (see Next steps, item 4).

### Test 1d: done (2026-12-01)

Rules: "Test 1d rules" below, followed unchanged. Each candidate gets a text label right before its image (`New photo:`, `Candidate A:` to `Candidate E:`) and the answer is a letter or "none". Harness: `scripts/test1d.py` (tests in `tests/test_test1d.py`); `llm.ask_json` got an optional `labels` argument (without it the requests are byte-for-byte the old ones). Results: `results/test1d/` (`summary.md`, `per_photo.csv`), local verdicts in `results/test2_qwen3.5-4b/` and `results/test2_gemma4-12b-it-qat/` (`scripts/test2.py --model <tag>`), caches in `runs/test1d_cache/` and `runs/test2/<model>/` (gitignored). A re-run makes no call and writes identical files. No paid call. `uv run pytest -q` passes (112 tests).

**Gemma fit check:** `gemma4:12b-it-qat` loads at 7.4 GB, 100% in GPU memory, with `num_ctx` 16384 (so no fallback was needed), about 3 s per call.

**Step 1: the 20 photos** (the same 20 as Test 1c; a prompt passes at 10 of 20)

| model | prompt | right of 20 | passes | answers |
|---|---|---|---|---|
| Qwen3.5 4B | letters | 4 | no | none 0, A 4, B 6, C 4, D 4, E 2 |
| Qwen3.5 4B | numbers (Test 1c) | 3 | no | Test 1c's run, not repeated |
| Gemma 4 12B | letters | 11 | yes | none 3, A 11, B 5, C 0, D 1, E 0 |
| Gemma 4 12B | numbers (Test 1c) | 7 | no | 0: 2, 1: 7, 2: 9, 3: 1, 5: 1 |

Qwen still does not follow the task with letters (it spreads its answers over A to E), so Qwen had no step 2. Gemma's best prompt is letters (11 vs 7), so only Gemma ran on all 162 photos.

**Step 2: Gemma 4 12B with letters, all 162 scored photos** (3.1 s per call, 0 invalid answers)

| picker | scored mild+hard | 95% interval (%) | all 162 scored |
|---|---|---|---|
| first choice (Test 1b) | 97/108 (89.8%) | 80.2 to 97.1 | 150/162 (92.6%) |
| Luna (Test 1b, old prompt, not re-run) | 102/108 (94.4%) | 89.2 to 98.3 | 153/162 (94.4%) |
| Gemma 4 12B, letters | 58/108 (53.7%) | 41.2 to 65.8 | 88/162 (54.3%) |

Gemma's answers over all 162: none 22, A 86, B 19, C 14, D 11, E 10. The right candidate is MegaLoc's rank 1 for every real photo, so it names it for about half of them. It is far below the first choice and Luna.

**Step 3: local verdicts under the Test 2 rules** (all 9 sets, 3 runs, same verdict prompt and wrong-photo check, one worker, $0; 849 calls each, 0 failures)

| measure | Qwen3.5 4B | Gemma 4 12B | Luna (Test 2) |
|---|---|---|---|
| verdict accuracy (mean of 3 runs) | 34.5% | 6.5% | 79.4% |
| on same / worse / repaired | 7.7% / 44.7% / 51.5% | 5.6% / 10.5% / 3.5% | 88.0% / 93.4% / 56.7% |
| all 3 runs agree | 30.7% | 74.5% | 88.3% |
| wrong-photo noticed | 71.8% | 88.5% | 34.6% |
| seconds per call | 3.0 | 3.1 | 4.3 |

The always-"same" baseline is 33.8% (balanced 33.3%). Qwen's 34.5% is no better than that baseline (it says "same" for only 7.7% of the same photos and guesses worse or repaired instead). Gemma is far below it.

**A Gemma 4 bug on Ollama 0.40.18 (found while checking step 3).** When one message holds several images, Gemma 4 sees only one of them (Qwen sees all). Check by the verifier: 3 solid colour images (red, green, blue) in one message got "dark green" from Gemma and "red, green, blue" from Qwen; one image per message got "red, green, blue" from both.
- **What it invalidates:** Gemma's number-prompt result in step 1 (7 of 20; the number prompt sends all 6 images in one message) and Gemma's Test 2 verdicts (the old and the new photo go in one message, so Gemma sees only one of the two photos; its 6.5% is not a fair test, and its high "wrong-photo noticed" rate likely comes from the same fault).
- **What it does not invalidate:** Gemma's letter prompt (one image per message), so step 1 (11 of 20) and step 2 (58/108) stand. Qwen's results also stand (Qwen sees all images in one message).
- **Diagnostic, not a rule's number** (the developer's run, not in the repo): Gemma's verdicts re-run with one image per message on `aligned` set_2 and `hard` set_2 gave 15 of 51 right (29.4%), with a strong lean to "repaired". It is better than 6.5% but is not above the always-"same" baseline (33.8% on all sets; the subset differs) and is far below Luna.
- `scripts/test2.py` now adds one general caveat line about this to its local-run summaries.

**Conclusion.** Neither local model is usable as the picker or the verdict model. Qwen3.5 4B cannot pick (4 of 20 with letters, 3 of 20 with numbers) and is at the baseline on verdicts. Gemma 4 12B picks 53.7% with letters (first choice 89.8%, Luna 94.4%); its verdicts are not a fair test because of the multi-image bug, and the fair diagnostic (29.4%) is still poor. **The first choice stays the free default, and Luna stays the verdict model.** `match.VLM_PROMPT` and `verdict.py` were not changed.

### Test 1c: step 1 failed (2026-12-01)

Rules: "Test 1c rules" below. Qwen3.5 4B with the clearer prompt got **3 of 20** right (the rule needs 10). Its answers: 1 three times, 2 eleven times, 3 four times, 4 twice. It still answers the image number, even though the prompt says "not the image number" (read as answer minus 1 it would get 11 of 20, a diagnostic only). So, by the rule, the run stopped: Qwen and Gemma 4 were not run on all 162 photos, the local verdicts were not run, and `match.VLM_PROMPT` was not changed. 20 local calls, 3.0 s each, no paid call. Results are in `results/test1c/summary.md` and the cache in `runs/test1c_cache/`. Also built: `llm.py` sends a temperature or a `num_ctx` only when `REWALK_VLM_TEMPERATURE` or `REWALK_VLM_NUM_CTX` is set (Test 1b's script sets temperature 0, as its cached run used), and `scripts/test1.py` and `scripts/test1b.py` keep a frozen copy of the old prompt. `uv run pytest -q` passes (100 tests). Test 1b and Test 2 re-ran from cache with byte-identical results.

### Reader check and UI (2026-11-30)

The report reader was checked by hand on all 11 PDFs in `data/reports` (there are 11, not 12), and the app page and `report.html` were redesigned. `uv run pytest -q` passes (48 tests). The counts for each PDF are in `results/reader_check.md`. The Test 1 and Test 2 rules and numbers did not change: `scripts/test1.py` and `scripts/test2.py` keep the old reader (`near_dup=False`) and now need `--allow-api` to make any API call. The verifier re-ran both with invalid keys: `results/test1` and `results/test2` came out identical, and the call count stayed at 849.

**New reader rules (the default, `near_dup=True`), and why**
- **Near-duplicate merge:** images with a 32x24 grayscale correlation of 0.99 or more are one photo. The PDF shows each photo more than once, recompressed, and the old reader kept every copy (453 on Meridian). A merged photo keeps all its pages, the text of all of them, the first copy's image and `source_sha256`, and a `source_sha256s` list. True copies are at 0.995 or more; the closest two different images (two charts) are at 0.957. Meridian goes from 453 to 225 photos. No real photo is wrongly merged in any of the 11 PDFs. Each image joins the first earlier picture it matches (no chaining), with pages visited in order, so a chain of slowly changing copies could stay split; none was seen. It takes 8 s on the largest PDF (Meridian, including saving every image).
- **Logos:** a picture on 6 or more pages (was 3) is a logo. The old rule dropped 5 real photos of `one_judiciary_2014` (each on 3 or 4 pages). In the data, real photos are on up to 5 pages (12 pictures on 4 or 5 pages) and the only logos are on 7 and 9 pages (the Bureau Veritas logo, in two reports). The margin rests on those few examples, so a real photo on 6 or more pages would be dropped.
- **White images:** an image with at least 60% pure-white pixels (all channels 250 or more) is dropped: 199 work-order labels, charts, tables and plans. Real photos reach 0.33 at most (a white roof); the least-white dropped images are donut charts at 0.63. Nothing between 0.33 and 0.60 is a photo. A real photo of snow or a white wall could still be lost; nothing like it is in the 11 PDFs.
- **Page-text bug:** a merged photo now carries the text of every page it is on. The fence photo `G2041-03` (Meridian pages 30, 141, 156, 206) gets all four. The verdict prompt says "report page(s)".

**What the reader still misses.** 37 real photos are narrower than 150 px (jh_johnson_2018 34, meridian_2018 3; portrait, 129x230). A proposal, **not done and waiting for a decision**: use 100 px with an aspect ratio of at most 3. It adds those 37 real photos and 4 non-photos (a "4tell" logo twice, the DC stars logo, a signature). Photos kept that are not photos: 3 to 6 per PDF (logos, tables, aerial maps).

**Fence re-check (12 real Luna calls on the 6 `G2041-03` worse/repaired photos that were wrong in all 3 Test 2 runs).** With the new reader every one matches `p030_1` (pages 30, 141, 156, 206) and the verdict prompt carries the text of all four pages. 11 of 12 answers are right (Test 2: 0 of 18). The reasons now name the fence or gate ("the chain-link fence is now visibly sagging and bent", "the chain-link fence appears newer and galvanized"). The one miss is a mild repaired photo (`d05be9c2`), called "same" once and "repaired" once. So the page text was the cause, and merging the pages fixes it. This is 12 calls on 6 photos, not a new Test 2. The Test 2 numbers are unchanged, because Test 2 keeps the old reader.

**UI changes.**
- App page: drop areas for the PDF and the photos, a progress bar (a percentage during verdicts, a moving bar for other steps), a log that follows the newest line unless you scroll up, the form resets after a start, state badges, light and dark themes, a layout for phone widths. All server text still goes in with `textContent`.
- `report.html`: a header with a link back to the runs list, summary tiles, verdict filter buttons, large side-by-side cards sorted worst first (with "pages 30, 141, ..." for merged photos), collapsible sections ("no new photo" starts closed), print CSS, light and dark. Everything is still escaped with `html.escape`.
- Checked in Edge through Playwright (verdicts on for 2 photos, verdicts off for all 27 of `hard/set_2`): the progress bar went 50, 100 percent, 0 broken images, 0 console errors, no sideways scroll at 390 px, filters work; the full run gave 25 replaced, 2 no match and 200 report photos with no new photo (225 photos in all). With verdicts off, the filter bar also has a "No verdict" button (added by the verifier).

### Review round (2026-12-01)

Round 1 of the website ("make it a review tool", features 1 to 6 of the web plan) is built and checked. `uv run pytest -q` passes (91 tests). `scripts/test2.py` re-run from its cache (invalid key, 849 calls before and after) left `results/test2` byte-identical, so the reader's ids, paths, pages, text and merging did not change. `scripts/test1.py` was not re-run (it is not touched by these files).

**What was built**
- **Review and sign-off.** Accept, change the verdict, wrong match, clear and a note on each card, saved at once to `runs/<id>/review.json` through `GET` and `POST /api/runs/<id>/review`. The report shows "N of M reviewed" and the home page "reviewed N/M". The report finds its run id from its own URL, so a report opened from disk or made by the CLI stays plain (no controls, no CSV link, no console errors).
- **Why this match and re-pick.** `match.match()` now returns the cosine similarity of every top-5 candidate (`top_scores`); `results.json` keeps `top` for replaced, newer-found and no-match rows. Each card has the 5 candidates with scores, "Use this one" and "None of these". A re-pick does not re-run the verdict, and the card says so.
- **Captions.** Each report photo has a `caption`: on iPlan pages the item name plus its condition ("Exterior Brick Wall- New Addition, Good", from the "Item / Description" block), else the text block just under or over the photo. The card title is the caption and the page text is in a "Report text" fold-out.
- **Needs review flags and filter.** First-choice score under 1.5 times the cutoff (LightGlue: under 2 times), `same_item` not "yes", the AI said "same", or a failed verdict. Flagged cards sort first inside their verdict. Verdicts off flags only on score.
- **CSV export** (15 columns, BOM, a leading `'` on any cell that starts with `=`, `+`, `-`, `@`, tab or CR) and **AI use** line (calls, tokens, dollars, time; `usage` in `results.json`).
- Validation is in the endpoint: status and verdict values, `match` only with `wrong_match` and only `none` or one of that row's top 5, note up to 2000 characters (422 or 400), 409 for a run that is not done, 404 for an unknown run. The run id is never made into a path. The Host and Origin checks cover the new routes.

**What the verifier checked**
- **Real runs through the app, as the page sends them** (Edge through Playwright): the Meridian PDF with `hard/set_2` and verdicts off (25 replaced, 2 no match, 17 s) and with 3 photos and verdicts on (3 worse, worse, repaired; 3 calls, 4,694 tokens, $0.0006). In all, **6 Luna calls** (the 3-photo run was done twice, because the caption fix needed a restart); the cap was 10.
- **In the browser:** accept, change verdict, wrong match, "Use this one", "None of these", note save, clear, reload (all persisted), the "N of M reviewed" count, every filter (the counts match), "Why this match" (5 candidates, one outlined, scores), "Report text", the AI use line, the CSV (25 rows by 15 columns, review columns match `review.json`), the home page "reviewed 5/25". 433 images, none broken, 0 console errors; no sideways scroll at 390 px, light and dark. A `file://` report shows no controls and has 0 errors.
- **Hostile input through the API:** a note `<img src=x onerror=alert(1)>` shows as text in the box and nothing runs; a note `=HYPERLINK(...)` comes out in the CSV as `'=HYPERLINK(...)`; a POST with a foreign `Origin` and a GET with a foreign `Host` get 403.
- **Bugs found and fixed:** (1) a wrapped iPlan description gave only its last line ("compartments, Good", "240V, Good", "Dual-Height, Fair - Good"); the lines are now joined. (2) A photo whose caption box reached a few points into the photo's bottom edge got the page header "C11" as its caption (10 photos on Meridian); the caption box may now overlap the photo by 15 points. (3) The "No verdict" badge was grey on grey, because the generic `.none` rule overrode its colour. (4) The "Use this one" and "None of these" buttons had no styling (white buttons in dark mode). (5) A changed verdict on a no-verdict card read "(the AI said No verdict)"; the note is dropped. Each has a test.
- **Caption quality (Meridian, 225 photos):** 212 read like item names or real captions ("Roof Coverings, Adhered Membrane, EPDM, Good", "Fence, Chain Link - Older, Poor", "Cooling Tower, Galv Steel / Avg, 101~200 Ton, Good", "Backflow Preventer in Boiler Room"). 13 do not: 6 photos on deferred-maintenance table pages read "Type Component Description Plan Type Year Expenditures" (the nearest text is a table header; one is replaced in the set_2 run), 3 chart images (pages 10, 11, 16) show a chart label, `p152_1` reads "C11" (the page header), and 3 cover photos have no usable text.

**Left**
- Captions for the table pages and chart images above (a table or chart label is taken as a caption); other PDF layouts than iPlan have only the nearest-text rule, checked on Meridian only.
- A re-pick is recorded, not applied: the report is not re-built and the verdict is not re-run.
- The home page counts reviews with a read of `review.json` for each finished run on every poll (one per second); fine for tens of runs.
- Round 2 (before/after slider, re-run and compare runs, shot list, run management) waits for the user's OK.

### Where we are (2026-12-01)

The full numbers are in `results/findings.md`; each test has its own "rules" and "done" section below.

**What the app does now (the defaults):**
- **Matching:** MegaLoc, keep its #1 if its score is at or above **0.18** (the user's choice). The LightGlue and VLM pickers were removed from the app and CLI (kept in `rewalk/match.py` for the test scripts). The CLIP / DINOv2 / MegaLoc choice stays, for research.
- **Verdicts:** Luna (`gpt-6-luna`) with the **original** verdict prompt (`rewalk/verdict.py`). The better prompt from Test 3b is **not in the app yet** (open item 1).
- **Review:** page-by-page review (Approve, Keep old photo, Not this one) and "Make updated PDF" (new photos in place, a "Photo updated" line, an "Updated photos" last page).

**What worked:**
- **MegaLoc for matching.** Its #1 was right for 104 of 104 real Meridian photos and all 125 Dallas photos. The only open question is "match or no match", and the cutoff settles that: 105 of 108 at 0.18 (Test 1f).
- **Test photos built from the report's own deficiency text** (Dallas). Every old photo shows a named defect, so "repaired" is fair. 112 of 125 edits were right first time.
- **The describe-then-compare verdict prompt (Test 3b).** Describe Photo 1, describe Photo 2, list the differences, then decide. It also says the report text describes Photo 1 only, enlarges the old photo and sends `detail: high`. Luna went from **79 to 91 of 100**: minor 48% to 72%, moderate 79% to 96%.
- **Small local model, good input:** Qwen 4B (free, on this PC) got 74 of 100 on Dallas against Luna's 79, with the same prompt.

**What did not work (don't repeat):**
- **Local VLMs as the picker** (Tests 1b–1e): Qwen answered the image number; Gemma answered "A" about half the time and loses images on Ollama 0.40.18; thinking did not help (Gemma 59/108).
- **LightGlue as the picker** (71/108): too few points on 300 px report photos, and repeating textures (brick, pavers).
- **More reasoning:** Luna high against default reasoning is +1.3 points; Qwen thinking on against off is +3, and it mostly moves errors (minor 15 → 9, repaired 18 → 25). The bottleneck is perception, not reasoning (`research_reasoning.md`).
- **"Same" as a scored answer:** an AI "same" edit is a re-draw that can change details, so it is not scored any more (a check only).
- **The hard level and code-added blur in verdict tests:** not realistic, so left out.
- **"One more small X" for minor edits** on photos that already show damage: lost among the old damage (13 of 25 too subtle). The generic size-based wording works.
- **The change map alone for minor damage** (Test 4, free part): AUROC 0.53 for minor against "same", which is chance. The AI redraw makes as many feature differences as a small defect. Scaling each map to 0–1 hid the signal, so the rules were amended to use raw scores.

**Test 4 (done, $0.35):** classic-vision guidance for Luna.
- **Results:** A0 91, aligned (A1) 92, close-ups where the change map fires (A2) 90, 2 x 2 zoom grid (A4) 93. Moderate, severe and repaired are 24/25/24 in every arm; minor is 18, 19, 17, 20.
- **No arm clearly beats A0.** The ranges overlap, and the run-to-run noise on identical requests is about 7%.
- **The zoom grid raises minor hits (72% to 80%) but also false "worse" on the "same" pairs (16% to 28%).** In signal-detection terms, sensitivity d' is 1.58 (A0) against 1.42 (A4). That is a shift towards saying "worse", not better seeing.
- **The change map's threshold (T = 0.79) fired on 0 minor pairs,** so A2 was almost A1.
- **Lesson:** more pixels or highlighted areas don't make a small real change stand out from the AI redraw's own differences. The limit is the test photos' noise floor as much as the model.

**Test 5 (done, $0.237 new Luna spend; Qwen free):** selective prediction (`k = 5`, Test 3b prompt on all 125 Dallas pairs, plus free Meridian Test 2 `k = 3` cross-check; `scripts/test5.py`, `results/test5/`). `uv run pytest -q` passes (193 tests).
- **Luna (`k = 5`):** single-run mean 89.4/100 (majority **90**: minor 17, moderate 24, severe 25, repaired 24; `same` 16/25). Neither `5/5` voting alone (88.0% cov, 9.1% risk) nor `flag_same` alone (80.0% cov, 10.0% risk) gets under 5% risk on all 125 pairs. **Combining both (`non-same & 5/5`) auto-approves 72.0% of the report (90/125) at 3.3% risk (96.7% precision, 3 errors)** — and 88.0% at 1.1% risk on the 100 scored pairs — for **$0.062 per 26-item report**.
- **Why both are needed:** `5/5` voting catches the split-vote false alarms on `same` (7 of 9 were `<5/5`), while `flag_same` catches the unanimous `5/5` misses on minor/moderate damage (7 of 10 unanimous errors were `"same"`).
- **Replicates on Meridian Test 2 (`k = 3`, 231 pairs, cached):** `3/3` alone 88.3% cov / 16.7% risk; `flag_same` alone 55.0% cov / 8.7% risk; **`non-same & 3/3` 47.6% cov (110/231) at 2.7% risk (97.3% precision, 3 errors)**.
- **Qwen3.5 4B (local, thinking off, `k = 5`, 4.2 s/call):** Test 3b's describe-then-compare prompt lifted Qwen from 71/100 (Test 3) to **89.6/100 mean** (**94/100** majority: minor 21, moderate 23, severe 25, repaired 25; **0/68 unanimous errors on the 100 scored pairs**). **Crucial catch:** on the 25 `same` redraws Qwen only got **2/25** majority (6.4 mean), over-calling `"worse"`. On all 125 pairs, `5/5` voting cuts Qwen's risk from 23.2% down to **6.8%** at 59.2% coverage (still above the 5% risk target).

**Open items:**
1. **Put the Test 3b prompt into the app** (`rewalk/verdict.py`), with the report context the reader can find (Dallas-style deficiency text; Meridian has only the item table). Re-check on Meridian.
2. **Research for the course** (`research_options.md`, untracked): Option 3 (Test 4) and Option 4 (Test 5) are **done**. Not started: Option 1 (blind / swap / conflicting text), Option 2 (human JND comparison), Option 5 (more models; Sol needs credentials).
3. **Figures and slides** for a 10-minute talk.
4. **Write-up:** fill the `[CHECK]` notes in `LLVM-Writeup.docx` by hand; the final write-up is due Fri Dec 4. It must say the test photos are AI-edited copies.
5. Smaller, still open: the 100 px reader rule ("Reader check and UI"); the caption reader takes a table header under photos on some Meridian pages (e.g. p. 29); the proposal update.

### Lessons for making AI-edited test photos (2026-12-01)

Collected from the v1 to v3 sets, Test 2's 35 always-wrong photos, the severity samples, the Luna and Qwen checks and `data/report_context.md`. Use these for the next report's set.

**Choosing the source photos**
1. Read the report first. For each item record the table fields (condition, plan type, comments, recommended work) and **look at the photo**: what is in frame, where the item is, what damage is visible (`data/report_context.csv` is the template).
2. Pick photos where the item is large, clear and lit. A dark, small or edge-on item (the chain-link gate `G2041-03`, the roof strip `B3011-02`) can't be judged in a 300 px report photo.
3. Avoid photos filed under two items, or record both in `also_matches`. On Meridian: `G2042-01` is mostly a floor grating, `G2033-01` is also "Railings", and `G2041-03` is the same picture as `B2011-02_2`. The page text then names the other item and the model answers about it.
4. Mix the conditions. Most Meridian items were Good, so a "repaired" edit had nothing to fix. Include items with visible damage or a report-named defect.
5. Report photos are small (median about 300 by 300 px). Only what shows at that size can be judged.

**Writing the edits**
6. Fit each edit to what is in the frame: damage on a part that is visible, and that suits the material (no rust on aluminium; use a water streak).
7. **Repaired only where there is something to repair**: visible damage in the old photo or a defect the report names. Otherwise the repair just looks "newer" and the model is right to say "same". On Meridian that was fair for only 5 of 26 items.
8. **A severity ladder for worse**, not one level:
   - minor: one small, early defect;
   - moderate: clear damage on part of the item;
   - severe: heavy damage.
   The old worse prompt said "The damage must be easy to see", so every worse photo was obvious.
9. Minor means **one** defect (no "and"). It must still be visible to a person looking at the item. 3 of 5 minor samples were invisible even side by side, so "noticed only when you look closely" was too weak.
10. Keep the fixed template parts word for word:
    - "Keep the camera position, framing, light and everything not mentioned exactly as they are."
    - "It must look like an ordinary, realistic phone photo. Remove the small date text in the bottom-right corner. Do not add people, readable text or license plates."
    - **Update (user, 2026-12-01):** drop "Do not add people, readable text or license plates." from future prompts.

**The image model**
11. `gpt-image-1.5` at **high input fidelity** keeps the photo's own cracks and stains. Low fidelity tidies them away, but it is needed for camera moves.
12. Make every category of a set with **the same model and settings, in one go**. A different model gives a different look, and the look can give away the answer. OpenAI says `gpt-image-1.5` was retired on 2026-12-01; the Azure deployment still worked that day.
13. Cost: about 6,500 tokens in and 1,900 out per image at high fidelity, about $0.11 each (the price is not confirmed). Size 1536x1024, quality medium, cropped back to 4:3.

**What the AI changes by itself**
14. A "same" edit is a re-draw, not a copy. It can move pavers, drop a sign or change a window's panes, so "same" is not truly unchanged. Verdict tests no longer score "same"; it stays in matching tests.
15. AI camera moves (mild 15°, hard 30°) add scene changes, and code-added blur is unrealistic. The hard level is left out of verdict tests, and new verdict sets use no blur.

**Process**
16. Dry run first (free). Then 5 paid samples per category. Then a check by eye in the viewer (*too subtle / right / too strong*), including that "same" has no accidental change. Remake a miss at most twice. Use only *right* photos.
17. Privacy: blur faces and plates before any upload; random file names; an "AI-edited" tag in the metadata; never share the photos.
18. Answer key per photo: source, report photo id(s), `also_matches`, expected verdict, severity, the exact prompt, model, tokens, and the eye-check mark. One photo per report photo per set, so the whole tool can run on one set.
19. Decoys: a few photos of another building (no Payne-style reuse in the gallery), whose answer is "no match".
20. **Minor on a photo that already shows damage** (Dallas): "one more small X" gets lost among the existing damage (13 of 25 too subtle, even with "easy to spot"). Use a generic wording instead, with no placement and no "clean spot", because rusty pipes have no clean surface: "Add a small amount of new {deficiency} that can be spotted fairly easily when compared with the original, but is not obvious, covering roughly 3-5% of the photo. Keep all the existing damage as it is." Not "easy to spot": that risks making it too obvious.

### Dallas test set: done (2026-12-01)

A second set of AI-edited test photos, built from the Dallas City Hall and Parking Garage PCA (Feb 2026) with the lessons above. Files are in `data/test_set_dallas/` (the folder README has the 25 picks); the photos are private and local.

**What was made**
- **25 of the 72 report photos, 5 edits each = 125 images:** same, minor, moderate, severe, repaired, one folder per category with one image per report photo. The report reader finds the same 72 photos and ids as `data/old_photos/dallas_2026/`. `answer_key.csv` has the expected verdict (same, worse for the three severities, repaired), the exact prompt and the tokens per image; `prompts.csv` holds the 125 prompts the user reviewed before anything was paid.
- **Every report photo already shows a named deficiency,** so "repaired" is fair for all 25 (on Meridian it was fair for 5 of 26), and minor, moderate and severe make that deficiency worse in steps.
- **Same model and settings for all:** `gpt-image-1.5`, high input fidelity, quality medium, 1536x1024 (1024x1536 for portrait), cropped back to the photo's own shape, no blur, no camera move. 21 photos are portrait and 4 landscape; all keep their shape within 1%.
- **Why 47 of the 72 were skipped** (43 not usable, plus 4 usable near-duplicates):
  - 15: readable text in frame (signs, nameplates, labels);
  - 15: the deficiency is not visible in the photo (age, performance or a part not shown);
  - 5: carpet with only a faint stain;
  - 5: busy, sideways or a person in frame;
  - 3: not a deficiency photo (cover, p. 8 overview, garage intro);
  - 4: usable but a near-duplicate of a picked photo (2 on the same page and deficiency, 2 carpet).
- **Process:** dry run, 5 paid samples per category, the user's eye check in the viewer, the other 100 images, then 13 remakes.

**Cost:** about **$15.29**, from the tokens in the key. The 125 images in the key hold 776,418 tokens in and 238,718 out, which is $13.85 at a guessed $8 per 1M in and $32 per 1M out. The 13 first-try minor photos that were replaced are no longer in the key; at the minor average ($0.111 each) they add $1.44. **The price is a guess, not confirmed.** The tests made no paid call.

**Eye check (the user):** 112 of 125 right. 13 of the 25 minor photos were too subtle (all other categories right), because "one more small X" is lost among damage already in the photo (lesson 20). The 13 were remade with a generic size-based wording and are now right: all 125 are `checked=right`.

**Matching check (free):** MegaLoc, first choice, cutoff 0.18, `near_dup=True`, verdicts off, one run per category folder with the Dallas PDF (72 report photos, report date 2026-02-20). The new photos carry a stored date of 2026-11-14, later than the report, so none was set aside and no `report_date` was needed (a photo with no stored date, or one before the report date, is set aside).

| Folder | Own report photo | Wrong photo | No match | Top 1 | Top 5 | Lowest score |
|---|---|---|---|---|---|---|
| same | 25 | 0 | 0 | 25/25 | 25/25 | 0.361 |
| minor | 25 | 0 | 0 | 25/25 | 25/25 | 0.387 |
| moderate | 25 | 0 | 0 | 25/25 | 25/25 | 0.281 |
| severe | 25 | 0 | 0 | 25/25 | 25/25 | 0.211 |
| repaired | 25 | 0 | 0 | 25/25 | 25/25 | 0.228 |

No misses in 125. The gallery is only the 72 Dallas photos, so this is an easier test than Test 1b's, and severe (lowest score 0.211, against a cutoff of 0.18) is the nearest to the cutoff.

**Next:** Test 3, the verdict test on this set: minor, moderate, severe and repaired only ("same" is not scored). Its own rules, with the pass rule, the call cap and a cost estimate, are written first, before any paid call.

### Test 3 rules: verdicts on the Dallas set (fixed before running, 2026-12-01)

Why: the Dallas set has, for each of 25 report photos, edits with a known answer at three damage levels and a repair, and every old photo shows a deficiency the report names. Test 3 asks how small a change each verdict model catches, and how well it sees repairs, with the report's own text as context. These rules are not changed after the results are in.

- **Pairs:** the 25 report photos (`data/old_photos/dallas_2026/<id>.jpeg`) x minor, moderate, severe and repaired from `data/test_set_dallas/` = **100 pairs**. "same" is not run or scored (the user's rule: an AI redraw is not truly unchanged). Matching is not part of Test 3 (all 125 matched, see "Dallas test set: done").
- **Expected:** minor, moderate and severe -> `worse`; repaired -> `repaired`.
- **Prompt (fixed):** the system message, `Photo 1 (old):` / `Photo 2 (new):` labels and one image per label, the schema `{reason, same_item, verdict}` (reason first, strict), and this text, with the report context taken from `data/report_context_dallas.csv` exactly (`system`, `deficiency`, `recommendation`):
  - System: "You compare two photos of the same spot at a property, taken years apart, for a building condition report. Photo 1 (OLD) is from the earlier report and may be lower quality (smaller, blurrier or faded). Photo 2 (NEW) is from a recent visit."
  - User: "Item in the report: {system}
Deficiency noted in the old report: {deficiency}
Recommendation in the old report: {recommendation}

1. Is it the same item? Judge by the things around and behind it that don't change between visits. The camera may have moved, so some things can be out of frame.

2. Look deeply and closely at the item in both photos for any damage, including minor damage. Small changes count: one new defect is enough for "worse". Use the deficiency the report describes to know what was already wrong.
   - worse: Photo 2 shows damage or wear that Photo 1 does not.
   - repaired: damage you can see in Photo 1 (or named in the report) is gone in Photo 2, or the item was replaced, refinished or repainted.
   - same: the condition has not changed.
   - cant_tell: not the same item, or the item can't be seen.

Differences in sharpness, light, colour or angle are not changes to the item. But don't dismiss clear damage in Photo 2 as the old photo just being too blurry to show it."
- **Models and runs:**
  - **Luna, high reasoning** (`gpt-6-luna`, `reasoning_effort: high` via `REWALK_VLM_REASONING=high`): **3 runs**, the main result.
  - **Luna, default reasoning** (nothing sent): 1 run, to see what high reasoning adds.
  - **Qwen3.5 4B, thinking on** (Ollama, `num_ctx` 32768, default sampling): 1 run (about 100 calls, 1 to 2 hours).
  - Sol: not run (no credentials yet); it gets these rules unchanged later.
  - One retry for an invalid answer; a second invalid answer is scored wrong.
- **Scores:** for each model and run: right per category (of 25) and over the 100; the share answered `worse`, `repaired`, `same` and `cant_tell` per category (so the step at which damage stops being seen shows); `same_item` "yes" rate; for Luna high, the mean over 3 runs and the share of pairs with the same answer in all 3 runs; tokens (reasoning tokens too), seconds and dollars per call. Baselines: always "worse" (75 of 100) and always "repaired" (25 of 100). Every miss is listed with its reason.
- **Cost cap:** about 400 Luna calls at about 1,400 in and up to about 1,500 out each, so at most about $0.40; the harness stops if Luna's spend passes $1.00.
- **Results:** `results/test3/` (`summary.md`, `per_pair.csv`); answers cached in `runs/test3_cache/<model>/run_<n>.json`, so a re-run makes no calls. One line goes into `results/findings.md`.

### Test 3b rules: a describe-then-compare verdict prompt for Luna (fixed before running, 2026-12-01)

Why: in Test 3 Luna (high reasoning) got 79/100. Its misses were mostly minor and moderate damage answered "same", with reasons that compare the new photo with the report's text ("consistent with the condition described") rather than with the old photo. The user approved a prompt built on published practice for image comparison (describe each image, then list differences; name the roles; compare amounts; full image detail). These rules are not changed after the results are in.

- **Pairs and scoring:** as Test 3 (the same 100 pairs, the same expected answers, the same baselines). Also, **as a check only (not scored)**, the 25 "same" photos, to see whether the prompt raises false "worse" answers.
- **Model:** Luna, `reasoning_effort: high`, **1 run** (the user's choice; 3 runs only if it helps and the user says so).
- **Images:** Photo 1 (the report photo) is enlarged to Photo 2's size (Lanczos) before sending; both are sent with `detail: "high"`. Labels `Photo 1 (old):` and `Photo 2 (new):`, one image per label.
- **Prompt (fixed):**
  - System: "You are a building condition assessor comparing two photos of the same spot taken years apart. Photo 1 (OLD) is from the earlier report and may be smaller, blurrier or faded. Photo 2 (NEW) is from a recent visit."
  - User: "What the old report said about Photo 1: {system}; {deficiency}; {recommendation}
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
   - cant_tell: not the same item, or the item can't be seen."
  - Schema (strict, in this order): `photo1_damage`, `photo2_damage`, `differences` (strings), `same_item`, `verdict`.
- **Cost:** about 125 calls, under $0.10; the harness stops at $1.00.
- **Results:** `results/test3b/` (`summary.md`, `per_pair.csv`); cache `runs/test3_cache/luna_high_v2/`.

### Test 4 rules: a classic-vision change map to guide the VLM (fixed before running, 2026-12-01)

Why (the user's research pick, "Option 3" in `research_options.md`): off-the-shelf VLMs have no built-in way to compare two images, and the strong change-detection systems add a difference-extraction step before the language model (Delta-LLaVA, arXiv 2604.14044). Test 4 asks whether a classic-vision step (align the photos, then map where they differ) helps Luna catch smaller damage, and what it does to false alarms. These rules are not changed after the results are in.

- **The change map (new `rewalk/change_map.py`, no API):**
  1. **Align:** LightGlue (DISK) point matches between Photo 1 (the report photo, enlarged to Photo 2's size) and Photo 2. Then a RANSAC homography warps Photo 1 onto Photo 2. If there are fewer than 15 inlier matches, or the homography is degenerate, it falls back to the plain enlarged photo, and this is recorded per pair.
  2. **Difference:** DINOv2-base patch features (`last_hidden_state`, not pooled) of the warped Photo 1 and of Photo 2, both at 518 px (37 x 37 patches). The score is 1 minus the cosine similarity per patch. Patches outside the warped area are ignored. The map is smoothed (3 x 3) and scaled to 0–1 per pair.
  3. **Regions:** the top 3 connected areas above the 90th percentile of the map, each at least 2 x 2 patches. Each is a box padded by 15%, ranked by mean score.
- **Arms (Luna, `gpt-6-luna`, `reasoning_effort: high`, `detail: high`, the Test 3b prompt and schema unchanged except for the one added line named below):**
  - **A0 (reference):** Test 3b as cached (Photo 1 enlarged, not aligned). Not re-run.
  - **A1, aligned:** Photo 1 is the warped one. No added line.
  - **A2, aligned + close-ups:** A1, then for each region k a `Area k, Photo 1:` and an `Area k, Photo 2:` crop (the same box in both, enlarged to 512 px on the long side). Added line, after the report text: "After the two photos come close-ups of the areas an image-comparison tool marked as most changed (Area 1 to Area {k}, Photo 1 then Photo 2). The tool also reacts to light and camera differences, so judge each area yourself, and look outside these areas too."
  - **A3, aligned + outlines:** A1, with the region boxes drawn as thin red numbered outlines on both photos. Added line: "Red numbered boxes on both photos mark the areas an image-comparison tool found most changed. The tool also reacts to light and camera differences, so judge each area yourself, and look outside the boxes too."
- **Pairs:** the 100 scored Dallas pairs of Test 3 (minor, moderate, severe, repaired), plus the 25 "same" pairs as a check only (not scored). 1 run per arm.
- **A finer severity ladder (step 2, after the arms):** for each of the 25 photos, blend the severe edit into the same edit only where they differ: the mask is the change map between same and severe (above the 80th percentile, feathered). Alphas are 0.15, 0.30 and 0.50, giving 75 images whose expected verdict is `worse`; they are free and made in code. Run A0's setup and the best of A1–A3 (most right on the 100; a tie goes to the simpler, A1 < A3 < A2). Report the share answered "worse" per alpha next to minor (the AI's own small edit) and severe (alpha 1).
- **Vision-only baseline (free):** the change map's top-region mean score as a detector. Report the AUROC for each worse level against "same" (a check on whether the map alone separates them), and the score by category.
- **Scores:** right per category and over the 100 per arm; the answers on the 25 "same"; the ladder detection rates; tokens, seconds and dollars; the alignment fallback count. 95% ranges come from resampling the 25 photos (2000 draws, seed 0).
- **Figures** (`results/test4/figures/`): one example strip per category (Photo 1 warped, Photo 2, heatmap overlay, boxes); detection rate against severity per arm (with ranges); the AUROC bar.
- **Cost:** about 3 arms x 125 calls plus 150 ladder calls, about 525 Luna calls, under about $1; the harness stops at $2. The developer builds and runs only the free parts and a 5-pair smoke test (about $0.02). The full paid run waits for the user's go-ahead with the cost shown.
- **Results:** `results/test4/`; cache `runs/test4_cache/`.
- **Amendment (2026-12-01, before any paid arm ran; only the 5-pair A2 smoke test had been made, and it is discarded):** the free run showed that scaling each map to 0–1 gives every map, even an unchanged one, three bright boxes, and that the raw score carries the signal (e.g. p029_2 minor 0.70 vs its same 0.39). The user approved these changes:
  - **Regions use the raw map** (1 − cosine, smoothed, not scaled). The threshold **T** is the 95th percentile, over the 25 "same" pairs, of each pair's highest raw patch score. It is set on the check-only "same" pairs, and is said so in the results. A region is a connected area with raw > T, at least 2 x 2 patches, padded by 15%, ranked by mean raw score, top 3. **If a pair has no region, A2 sends no close-ups and no added line** (it equals A1 for that pair).
  - **A3 (outlines) is dropped.** It is replaced by **A4, aligned + zoom grid**, which uses no change map. Both photos (aligned) are cut into 2 x 2 equal quarters. After the full photos come 4 pairs, `Quarter k (top left / top right / bottom left / bottom right), Photo 1:` and `…, Photo 2:`, each enlarged to 768 px on the long side. Added line, after the report text: "After the two photos come close-ups of the four quarters of both photos (top left, top right, bottom left, bottom right; Photo 1 then Photo 2), so you can look at small details. Check every quarter."
  - **Best arm** among A1, A2 and A4 by right on the 100; a tie goes to the simpler (A1 < A2 < A4). The ladder runs A0 and the best arm, as before.
  - **The vision-only AUROC is reported on the raw score first,** with the scaled score beside it.
  - **Cost:** about 450 Luna calls, about $0.40; the stop stays at $2.

### Test 5 rules: selective prediction — how much can be automated safely? (fixed before running, 2026-12-01)

Why ("Option 4" in `research_options.md`, lean Path B): Test 3b reaches 91/100 on Dallas, and Test 4 showed that classic-vision alignment, change maps and zoom do not improve sensitivity (`d′` 1.58 vs 1.42) while identical requests still vary on about 7% of pairs. Because Re-Walk now builds an updated PDF from approved photos, the practical question is: **how much of a report can be auto-approved at low error (<= 5% risk / >= 95% precision), and what must go to a human reviewer?** Running the exact same Test 3b prompt on Qwen3.5 4B (thinking off, free local) also answers the open question in `research_reasoning.md`: whether describe-then-compare helps the 4B model as much as Luna. These rules are not changed after the results are in.

- **Pairs:** the 125 Dallas pairs of Test 3b (100 scored: minor, moderate, severe, repaired; plus the 25 `same` AI redraws). Every selective-prediction metric is reported on **both** (1) **all 125 pairs** (realistic mix with false-alarm risk; AI-redraw caveat noted) and (2) the **100 scored pairs** (clean ground truth). As a free cross-check (0 calls), the same metrics are computed on the cached **Meridian Test 2** runs (`runs/test2/luna/run_1..3`, 231 matched pairs, `k = 3`).
- **Prompt, images and schema:** Test 3b's exact `SYSTEM`, `PROMPT`, `SCHEMA`, `LABELS`, and Lanczos-enlarged Photo 1 (unchanged). One retry per invalid or refused call (Azure `BadRequestError` / content filter counts as invalid, same as Test 4); a second failure is recorded as `verdict: None` (counts as wrong and as its own vote).
- **Arms (`k = 5` independent runs per pair):**
  - **Luna (`luna`):** `gpt-6-luna`, `reasoning_effort: high`, `detail: high`. Run 1 is reused read-only from Test 3b's cache (`runs/test3_cache/luna_high_v2/run_1.json`); runs 2 to 5 are 4 new runs (500 calls) cached in `runs/test5_cache/luna/run_<2..5>.json`.
  - **Qwen (`qwen`):** local Ollama `qwen3.5:4b`, `think: off`, `num_ctx: 32768`, default sampling (`REWALK_VLM_TEMPERATURE` unset). 5 runs (625 calls, free) cached in `runs/test5_cache/qwen/run_<1..5>.json`.
- **Majority verdict and vote confidence (per pair, across the `k` runs):**
  - Valid votes are the answers with `verdict` in `{same, worse, repaired, cant_tell}`. Invalid answers (`None`) each count as a non-matching wrong vote (so 4 `worse` + 1 invalid has agreement 4/5).
  - If one valid verdict has strictly more votes than every other valid verdict, it is the **majority verdict** and `agreement = top_count / k`. If two or more valid verdicts tie for top count (or no run is valid), `tied = True`, majority verdict is `None` (wrong if forced at 100% coverage), and it ranks below any non-tied pair with the same `top_count`.
  - Ties in `agreement` are broken by lower Shannon entropy of the `k`-vote distribution (`-H(p)`), so `3-2` ranks above `3-1-1`.
- **Selective-prediction policies (all evaluated with zero fitted parameters):**
  1. **Vote agreement (`agree`):** auto-approve pairs with `not tied` and `agreement >= tau` for `tau` in `{5/5, 4/5, 3/5}` (plus full 100% coverage).
  2. **App class rule (`flag_same`, matching `rewalk/pipeline.py`):** auto-approve only pairs whose majority verdict is `worse` or `repaired` and whose winning votes all have `same_item == "yes"`; hold `same`, `cant_tell`, and ties for human review.
  3. **Combined (`agree + flag_same`):** auto-approve only pairs that pass `flag_same` **and** have `agreement >= tau` (`5/5`, `4/5`, `3/5`).
- **Metrics (with 95% scene-level bootstrap intervals over the 25 Dallas photos, 2000 draws, seed 0):**
  - Single-run accuracy (each of the 5 runs and their mean) vs **5-run majority accuracy** (all 100, by category, and on the 25 `same`).
  - **Unanimous (`5/5`) share** and **unanimous error rate** (how often a 5/5 answer is still wrong — measuring overconfidence).
  - For each policy and threshold: **coverage** (share auto-approved), **risk** (error rate among auto-approved) and **precision** (`1 - risk`), plus **highest coverage at <= 5% risk** (and at <= 10% risk).
  - **AURC** (Area Under the Risk–Coverage curve, using exact expected risk over ties at the same score) alongside the **Oracle AURC** and random-abstention baseline (overall error rate).
  - Cost and time per 100 pairs and per 26-item report for `k = 1`, `k = 3` and `k = 5`.
- **Figures** (`results/test5/figures/`): (1) `risk_coverage.png` (2 panels: all 125 pairs and 100 scored pairs; Luna and Qwen `agree` curves, `agree + flag_same` operating points, oracle, and a dashed 5% risk target line); (2) `agreement_breakdown.png` (counts of `5/5`, `4/5`, `<=3/5` split by right vs wrong across categories for Luna and Qwen).
- **Cost:** Luna 500 new calls (about $0.24 at $0.10 in / $0.50 out per 1M); hard stop `CAP = $0.60` (new spend in `runs/test5_cache/luna/`). Qwen is free (local). Paid calls require `--go`; running without flags scores whatever is cached plus the free Meridian cross-check.
- **Results:** `results/test5/` (`summary.md`, `per_pair.csv`, `risk_coverage.csv`, `figures/`); cache `runs/test5_cache/`.



### Report page round 2: page-by-page review and an updated PDF (plan, 2026-12-01)

Why: the report page lists cards worst first, so a user can't follow the PDF, can't see where a photo sits on its page, and has no way to get the finished document. The user asked for: walk the report page by page; show which photo is the reference and which is the new one; an Approve button that shows "Approved"; once the report is gone through, a button that makes the same PCA PDF with the new photos in the places of the old ones.

**1. Keep where each photo sits (reader, `rewalk/pdf.py`).**
- Each report photo gets `places`: one `{page, xref, rect: [x0, y0, x1, y1]}` (PDF points, from `page.get_image_rects`) for **every copy** of it, merged near-duplicates included. Today the reader drops the xrefs, so a photo printed twice could only be replaced once.
- `results.json` also keeps each page's size, so the page image can show where the photo is.
- Runs made before this have no `places`. They still open, but the PDF button says "re-run this report to make a PDF".

**2. A page-by-page review view (the default report page).**
- **Order:** only pages with at least one replaced photo, in page order. If the first replaced photo is on page 20, the walkthrough starts at page 20. A photo printed on several pages is shown at its first page, with a note "also on pages 41, 88".
- **One screen per page:**
  - On the left, the page image with each replaced photo outlined and numbered.
  - On the right, one panel per photo: the **reference** (the report photo, labelled "In the report, 2018") next to the **new photo** (labelled "New, 2026-…"), the item caption, the AI verdict and reason, and the flags.
- **Actions per photo:**
  - **Approve:** the photo shows a green **Approved** badge.
  - **Keep the old photo:** a grey "Kept" badge.
  - **Not this one:** the top-5 re-pick that exists now.
  - A note, and **Undo**.
  - Keys: A approve, K keep, ← → previous and next page.
- **Navigation:**
  - A page strip at the top ("p20 ✓  p23 ●  p30 …"), where ✓ means every photo on that page is decided.
  - A progress bar ("18 of 25 decided").
  - **Next undecided**.
- **Other parts of the report:** the summary, the set-aside photos, the no-match photos, "newer photo found" and the CSV link move to an **Overview** tab, with the same content as now.
- **Look:** works at phone width and in dark mode, like the current page. The CLI's static report (opened from disk) stays read-only.

**3. Decisions are saved as now (`review.json`, the existing API).**
- Approve is `accepted`, or `changed` if the verdict was edited.
- Keep the old photo is `wrong_match` with match `none`.
- A re-pick is `wrong_match` with another report photo.
- No new storage. Old reviews still read the same.

**4. Make the updated PDF (new `rewalk/pdf_update.py`, plus `POST /api/runs/{rid}/pdf` and `GET /api/runs/{rid}/report_updated.pdf`).**
- **Starts from:** the original PDF (`inputs/report.pdf`). It is never changed; the output is a new file.
- **Which photos are replaced:** for every approved photo (or re-picked photo, at the report photo the reviewer chose), the new photo goes in at **every** place of that report photo.
- **How:**
  - The new photo is cropped to the old photo's shape (centre crop, so the page layout doesn't move) and resized for print (about 200 dpi at its printed size, JPEG).
  - It is then swapped in with PyMuPDF's `page.replace_image(xref, ...)`, which keeps the position and size.
  - Text, tables and the rest of the page stay byte-for-byte the same.
  - Photos that were kept, not decided, or never matched stay as they are.
- **Button:** "Make updated PDF" is enabled once every replaced photo has a decision. Before that it says "7 photos still to decide". The result is a download link, plus "made from 18 approved photos" and the time.
- **If the same report photo gets two new photos** after re-picks, generation stops and names them, so the user decides.
- **Risks to check:**
  - Images with a transparency mask (`smask`).
  - Images drawn rotated.
  - An xref shared by a logo and a photo (logos are never replaced).

**5. Tests and checks.**
- **Unit tests** with a small PDF made in the test (two pages, one image used twice, one image with a mask):
  - after an update the same rects show the new image;
  - the text and page count are unchanged;
  - kept photos are untouched;
  - a conflict stops it.
- **API tests:**
  - the button rules (blocked until all are decided);
  - a re-pick goes to the chosen photo;
  - old runs without `places`.
- **Browser check in Edge on a Meridian run:**
  - go page by page and check the order, the outlines and the badges;
  - approve, keep, re-pick and undo;
  - reload, and the decisions are kept;
  - make the PDF, open it, and compare rendered pages before and after (only the replaced photo areas change);
  - 0 console errors, phone width and dark mode.

**User's answers (2026-12-01):** (a) **yes**: each new photo gets a small line under it, "Photo updated <date of the new photo>", in a plain small font, placed in the white space under the photo (or over its bottom edge on a light band if there is no room); (b) **yes**: a last page "Updated photos" lists each one with its page(s), item, old and new date, the AI verdict and the reviewer's decision; (c) **yes**: the button works only when every replaced photo has a decision.

**Not in this round:**
- changing the report's text (condition ratings, costs);
- photos that match nothing in the report (they are listed, not added to the PDF);
- Round 2's slider and compare features.

### Report page round 2: done (2026-12-01)

**Built.**
- **Reader** (`rewalk/pdf.py`): each report photo has `places` (page, image xref, rectangle in PDF points) for every copy, merged near-duplicates included; `results.json` has `page_sizes`. `read_report` gives the same photos, ids, order and image bytes as before (checked on the Meridian PDF, near-duplicates on and off: 453 and 225 photos); it only adds the new fields.
- **Report page** (`rewalk/web_report.py`): the default view is Pages. It shows only the pages that have a replaced photo, in page order, with a strip of page buttons (p29 ✓ / ●), a progress bar and "Next undecided". On the left is the page image with each photo outlined and numbered; on the right is one panel per photo with the reference and the new photo, the verdict, Approve (A), Keep old photo (K), Not this one, Undo and a note. The left and right arrow keys change the page. The summary, set-aside, no-match and the rest moved to an Overview tab. The static report opened from disk stays read-only.
- **Decisions** use the existing review statuses and API, with no new storage (approve is `accepted`, or `changed`; keep is `wrong_match` with `none`; re-pick is `wrong_match` with another photo).
- **Updated PDF** (`rewalk/pdf_update.py`; `POST` and `GET /api/runs/<id>/pdf`, `GET .../report_updated.pdf`). It reads `inputs/report.pdf` and writes `report_updated.pdf` and `report_updated.json` in the run folder; the original is never written. Each new photo is centre-cropped to the old photo's shape, cut to at most 150 dpi at its printed size (JPEG quality 85) and written into the old image object, so every place that draws it changes and position and size stay. Each swapped photo gets "Photo updated <date>" under it (or on a light band over its bottom edge if there is text there), and the last page(s), "Updated photos", list page(s), item, old and new date, AI verdict and decision.
- **409 rules:** photos still undecided (the message counts them), two new photos for one report photo (named), every photo kept, no replaced photos, a run without `places` ("re-run this report"), no `report.pdf`.

**Checks.**
- `uv run pytest -q`: 165 passed (13 in `tests/test_pdf_update.py`: reader places, swap at every place, text and page count unchanged, kept photos byte for byte, rotated page, soft mask, decisions, button rules, re-pick, conflict, all kept, old runs, Host and Origin, unknown run).
- Edge through Playwright on the Meridian PDF with `data/test_set/set_2` (verdicts off, MegaLoc, own port): page order, outline counts, Approve, Keep, re-pick and Undo, the keys A, K and the arrows (ignored while typing a note), a note, a reload (decisions and note kept), the button blocked until 26 of 26 were decided, the conflict message (p035_1 re-picked to the approved p029_1), making and downloading the PDF, and "Decisions changed since: make it again". 0 console errors apart from the expected 409 of the conflict test; no sideways scroll at 1366 and 390 px; dark mode fine.
- PDF diff at 144 dpi: 221 pages became 223; no changed pixel outside the replaced photos and the line under them; the text and the 36 outline entries are the same; 52 "Photo updated" lines for 52 places; the original file is unchanged.

**Decisions made while building.**
- Each copy of a photo is a separate image object in the PDF, so each is swapped and cropped to its own shape; a picture drawn at different shapes is cropped to the first and noted.
- `page.replace_image` is not used: it leaves a second copy of the JPEG in the file (7.7 MB became 18.7 MB). The JPEG is written into the old image object instead.
- A re-pick sends the new photo to the report photo the reviewer chose; the AI verdict was for the first match, and the panel says so.
- Pages view: the page image is sticky while the cards scroll and is no taller than the window; the page strip wraps.

**Risks.** An image with a soft mask (`smask`) loses the mask (the new photo has none). An image drawn rotated or mirrored, or on a rotated page, is skipped and listed in the notes (button message and last page); none occurred in the Meridian PDF. A logo is never replaced (logos are dropped from the photo list). Making the PDF for 26 photos takes about 2 s.

**PDF size.** Meridian original 7.66 MB; first build 18.7 MB (two copies of each new JPEG, 200 dpi, quality 90); now 10.5 MB (1.38 times the original; 150 dpi, quality 85, one copy; the report's own photos are about 100 dpi).

**Left.** The static CLI report has no PDF button (the web app only). The AI verdict is not re-run after a re-pick. Not tried with a verdicts run or with a report that has rotated photos. The user has not yet looked at the final layout.

### Severity photo set: minor and moderate damage (plan, 2026-12-01)

Why: every "worse" test photo shows heavy damage that is easy to see (the edit prompt said "The damage must be easy to see"), so Test 2 never asks whether a model notices small changes. Real re-walks mostly find early wear. This adds two smaller steps of damage, so "worse" becomes a 3-step scale: **minor, moderate, severe** (severe = today's "worse").

- **One AI-edited photo per report photo per category,** as before: the 26 Meridian report photos the v2 set was made from get **1 minor and 1 moderate edit each (52 new photos)**. same, severe (`worse`) and repaired already exist in `data/test_set/`.
- **How:** the same model and settings as the v2 set (`gpt-image-1.5`, high input fidelity, quality medium, 1536x1024 cropped back to 4:3), camera and framing unchanged, **no blur, no camera move**. One defect wording per item and step, written like the v2 `WORSE` list but smaller.
- **Prompt template** (the same for every item; only `{item}`, `{defect}` and one line change):
  > Add {one small, early sign of wear | some clear damage} to the {item}: {defect}. {minor: Keep it small: it should cover only a small part of the photo and be noticed only when you look closely, not at a glance. | moderate: It should be clearly visible, but limited to part of the {item}; not heavy or widespread damage.} Change nothing else. Keep the camera position, framing, light and everything not mentioned exactly as they are. It must look like an ordinary, realistic phone photo. Remove the small date text in the bottom-right corner. Do not add people, readable text or license plates.
- **Output:** `data/test_set_severity/minor/set_1/` and `data/test_set_severity/moderate/set_1/` (26 photos each, one per report photo, so the whole tool can run on each folder), plus `answer_key.csv` with v2's columns and `severity` (minor or moderate); `expected_verdict` is `worse` for both.
- **Steps:** (1) a free dry run; (2) the defect wordings and the real price are shown to the user; (3) after a go-ahead, 5 paid samples of each step for the user to look at, and the wording is tuned; (4) the other 42; (5) a check by eye in a viewer: *too subtle*, *right*, or *too strong*. A miss is made again (at most twice), and only *right* photos are used.
- **Cost:** shown before any paid call (about 440 tokens in and 1,940 out per image in the v3 set).
- **Then a verdict test (Test 3)** on the 26 report photos x same, minor, moderate, severe and repaired (130 pairs), with its own rules written first. The share answered "worse" at each step shows how small a change the model can catch.
- **Hard photos are left out of verdict tests from now on** (the user: not realistic). They stay in matching tests.
- **"same" is left out of verdict scores from now on** (the user, 2026-12-01): the AI-made "same" photos are re-drawn and not truly unchanged (e.g. the paving pavers move), so a "worse" answer on them can be right. Verdict tests score minor, moderate, severe and repaired only; repaired is always shown beside them, since it is the only check left against a model that leans to "worse". The "same" photos stay in the matching tests.

### Test 1f rules: a fairer cutoff for MegaLoc's #1 (fixed before running, 2026-12-01)

Why: in Test 1b the cutoff rose to 0.2801 because 16 of the 20 negatives come from the same PDFs as the distractors, so a negative often found another photo of its own building. Every first-choice miss there was a right #1 under that cutoff. Test 1f sets the cutoff with negatives that can't find their own report, checks it on new negatives it never saw, and decides the app's cutoff. Tests 1 to 1e and their results stay as they are. These rules are not changed after the results are in.

- **Embedder and picker:** MegaLoc, first choice (keep #1 if its score is at or above the cutoff). Test 1b's embedding cache is reused; no VLM, no API call.
- **Galleries:** as in Test 1b. Real photos and decoys are matched against Meridian + distractors (926) and against Meridian alone (225).
- **Own report left out:** a negative from report X is matched against the gallery **without any photo of report X**. That is the real case: a photo of something not in the report has no own-building photo in it. Test 1b's twin removal stays.
- **Calibration:** `set_1` of all three levels plus the same 20 negatives (`results/test1/negatives.txt`), own report left out. The cutoff is set by the Test 1 rule (most right; the midpoint of the tied range), once per gallery.
- **New scored negatives:** 40 more, `random.Random(1).sample(pool, 40)` from the same pool as Test 1's (`data/old_photos/`, the same reports, Payne left out) minus the 20, own report left out. They are never used to set a cutoff.
- **Scored:** `set_2` and `set_3` (162 photos; 108 mild+hard) plus the 40 new negatives. A real photo is right with the right #1 at or above the cutoff; a decoy or negative is right with "no match".
- **Three cutoffs, all reported on both galleries:** 0.1889 (the app now), 0.2801 (Test 1b) and the new one. For each: right on the 108 mild+hard (with the 95% scene bootstrap, 2000 draws, seed 0), right on all 162, decoys matched (of 6) and new negatives matched (of 40). Shown beside Luna (102/108) and the first choice in Test 1b (97/108). List every negative that gets matched, with its score and its #1, and save a contact sheet of them (negative | its #1) in the results folder for a look by eye.
- **The app's cutoff (decides):** of 0.1889 and the new cutoff (distractor gallery), the one with more right on the 162 scored photos plus the 40 new negatives becomes `CUTOFF["first"]["megaloc"]` in `rewalk/match.py`. A tie keeps 0.1889. If they differ, the change is a separate commit after the results are written.
- **Cost:** none. Everything is local and cached.

### Test 1e rules: thinking on and one worked example for local VLMs (fixed before running, 2026-12-01)

Why: in Test 1d the local models answered with thinking off and the answer first (about 7 tokens out), while Luna spends about 212 tokens out per picker call, so it reasons before it answers. Small models may also need to see one solved example. Test 1e checks both on 10 photos. Tests 1 to 1d and their results stay as they are. These rules are not changed after the results are in.

- **Models:** Qwen3.5 4B (`qwen3.5:4b`) and Gemma 4 12B (`gemma4:12b-it-qat`).
- **Two setups per model and task:**
  - **T:** thinking on, and the reason comes first in the answer.
  - **TE:** T plus one worked example before the real question.
- **Local settings:** `/api/chat`, `think: true`, the schema as `format`, `num_ctx` 32768, the model's default sampling, one retry for an invalid answer (then "no match" or a failed verdict). Every message holds one image: Gemma 4 on Ollama 0.40.18 sees only one image when a message holds several (Test 1d). If a model spills to the CPU at 32768, use 16384 and say so. If Ollama refuses `think: true` for a model, that model runs with thinking off and it is said so.
- **Picker task.** The Test 1d letter prompt, labels and candidates, unchanged, with the schema `{"reason": string, "choice": "A".."{last}" or "none"}`, strict, with `reason` first.
  - **Example (TE):** the first set_1 mild or hard real photo (sorted by key) whose right report photo is in its Test 1b top 5. Its right candidate is moved to position C (swapped with whatever is there), so the example does not teach "answer A". It is sent as past turns: the labelled images and the question as user messages, then an assistant message `{"reason": "The new photo shows the same building element as Candidate C, in the same place, from a slightly different angle.", "choice": "C"}`.
  - **Check photos:** the first 10 of Test 1c's 20 (in the order they were sampled).
  - **Pass:** 5 or more of 10 right.
- **Verdict task.** The Test 2 verdict prompt text, unchanged. Each image is its own message, with `Image 1:` before the old photo and `Image 2:` before the new one, then the prompt as the last user message. The schema is `{reason, same_item, verdict}`, in that order, strict.
  - **Example (TE):** the first set_1 real photo (sorted by set, then name) whose match in `runs/test2/match` is right and whose `expected_verdict` is "repaired", with its own page text. It is sent as past turns, with the assistant message `{"reason": "The same building element in the same place; the damage in the old photo has been fixed in the new one.", "same_item": "yes", "verdict": "repaired"}`.
  - **Check photos:** 10 real photos from set_2 and set_3 (all levels) whose match in `runs/test2/match` is right, picked with `random.Random(0).sample(sorted(keys), 10)`. They are scored against `expected_verdict`, beside Luna's run 1 answers on the same 10 (from the cache, free) and the always-"same" baseline.
  - **Worth a full run:** 7 or more of 10, and no more than 1 behind Luna on the same 10. The full Test 2 run with thinking is **not** part of Test 1e: its time is estimated and the user decides.
- **Step 2, picker on all 162 scored photos:** each model's best passing picker setup (more right; a tie goes to T) runs, reported as in Test 1d beside the first choice (97/108) and Luna (102/108). If the measured time says it would take more than 3 hours for a model, stop and ask the user.
- **Report:** right counts, answer counts, seconds and tokens out per call, and how often thinking ran into the context limit.
- **The app is not changed.** **Cost:** no paid calls.

### Test 1d rules: lettered candidates, Gemma 4 and local verdicts (fixed before running, 2026-12-01)

Why: in Test 1c, Qwen3.5 4B still answered the image number (3 of 20). Test 1d drops the numbers altogether: each candidate gets a text label right before its image, and the answer is a letter. Gemma 4 12B is checked too, and both local models get the Test 2 verdict test. Tests 1, 1b and 1c and their results stay as they are. These rules are not changed after the results are in.

- **Letter prompt (fixed text).** The message is the labelled images in order, then the question:
  - Before the new photo: `New photo:`. Before each candidate: `Candidate A:`, `Candidate B:` and so on (A to E for 5 candidates, in MegaLoc's rank order).
  - The question, after the last image:
    > Above are a new photo of a building and {k} candidate photos from an older report, labelled Candidate A to Candidate {last}. Which candidate shows the same building element in the same place as the new photo? The item may have changed (damage, repair) and the camera may have moved a little. Answer with the candidate's letter, or "none" if none of them shows it.
  - Schema: `{"choice": one of "A".."{last}" or "none"}`, strict.
  - With Ollama, each label and its image is one user message, and the question is the last user message. With Azure, the same order goes in one message as interleaved parts.
- **Candidates, scoring and photos:** the same as Test 1b and Test 1c (Test 1b's MegaLoc top 5 on the distractor gallery; the 162 scored photos; the same 20 check photos as Test 1c).
- **Local settings:** as in Test 1c (`/api/chat`, thinking off, `num_ctx` 16384, default sampling, one retry, then "no match"). For the Gemma fit check, time 5 calls first. If `ollama ps` shows any part on the CPU, use `num_ctx` 8192. If it still spills, use `gemma4:e4b-it-qat` and say so.
- **Step 1, the 20-photo check.** A prompt passes for a model at **10 or more of 20 right**.
  - Qwen3.5 4B with the letter prompt.
  - Gemma 4 12B (`gemma4:12b-it-qat`) with the letter prompt and with Test 1c's number prompt.
  - Report the answer counts for each.
- **Step 2, all 162 scored photos:** each model runs with its best prompt from step 1 (more right; a tie goes to letters), if that prompt passed. Report the same tables as Test 1c, beside Test 1b's first choice (97/108) and Luna (102/108, old prompt, not re-run). There is no pass rule.
- **Step 3, local verdicts, run whatever steps 1 and 2 show:** Qwen3.5 4B and Gemma 4 12B under the **Test 2 rules, unchanged** (all 9 sets, 3 runs, the same verdict prompt and wrong-photo check), with the local settings, one worker, and their own cache folders, at $0. Compare with Luna's Test 2 numbers. The verdict prompt has no candidate numbers, so it is not affected by steps 1 and 2.
- **The app's picker prompt is not changed** in Test 1d. Luna was never tried with letters; that is decided later.
- **Cost:** no paid calls.

### Test 1c rules: a clearer picker prompt and local VLMs (fixed before running, 2026-12-01)

Why: in Test 1b, Qwen3.5 4B answered the image number, not the candidate number, so it scored 0 under the rule. Test 1c fixes the prompt, checks the fix on a small set, and, if it helps, runs Qwen and Gemma 4 on the full set. Test 1 and Test 1b and their results stay as they are. These rules are not changed after the results are in.

- **New picker prompt (fixed text):**
  > Image 1 is a new photo of a building. After it come {k} candidate photos from an older report, in order: the first one after image 1 is candidate 1, the next is candidate 2, and so on up to candidate {k}. Which candidate shows the same building element in the same place as image 1? The item may have changed (damage, repair) and the camera may have moved a little. Answer with the candidate number from 1 to {k}, not the image number, or 0 if none of them shows it.

  The schema, the images and their order are unchanged. `scripts/test1.py` and `scripts/test1b.py` keep a frozen copy of the old prompt, so their results don't change.
- **Candidates:** the same top 5 as Test 1b, from MegaLoc on the distractor gallery. Scoring is the same as Test 1b.
- **Local settings:** Ollama's `/api/chat`, thinking off, the schema as `format`, `num_ctx` 16384, and the model's default sampling, as Luna has. Test 1b's Qwen run used temperature 0, so this is a difference. An invalid answer is asked once more. A second invalid answer counts as "no match".
- **Step 1, the small check:** Qwen3.5 4B (`qwen3.5:4b`) with the new prompt answers 20 scored mild+hard real photos, picked at random with seed 0 from the 104. **The fix "makes a difference" if at least 10 of the 20 are right.** Also report the answer counts (how often 0 to 5).
- **Step 2, only if step 1 passes:** Qwen3.5 4B and then **Gemma 4 12B** (`gemma4:12b-it-qat`) with the new prompt answer all 162 scored photos.
  - Report: right picks by level and edit type, the 95% scene bootstrap on mild+hard (2000 draws, seed 0), the answer counts, and seconds per call.
  - Show them beside Test 1b's first choice (97/108) and Luna (102/108). Luna is **not** re-run with the new prompt, because that would cost money; it answered the old prompt as meant (1 on 154 of 162).
  - There is no pass rule. Test 1c measures.
- **Gemma fit check:** time 5 calls first. If `ollama ps` shows any part on the CPU, retry with `num_ctx` 8192. If it still spills, use `gemma4:e4b-it-qat` instead and say so.
- **Step 3, local verdicts:** under the **Test 2 rules, unchanged** (all 9 sets, 3 runs, the same verdict prompt and the same wrong-photo check), run Qwen3.5 4B and Gemma 4 12B with the local settings above. Each gets its own cache folder, and the price is $0. Compare them with Luna's Test 2 numbers.
- **The app:** if step 1 passes, `rewalk/match.py`'s `VLM_PROMPT` becomes the new prompt.
- **Cost:** no paid calls. Everything is local.

### Test 1b rules (fixed before running, 2026-11-30)

Why: Test 1 can no longer separate the options (MegaLoc is at 100% top-1 and top-5, and the first choice and the VLM are 1 photo apart). Test 1b makes matching harder, adds a newer embedder and a local VLM picker, and adds measures that need no cutoff. Test 1 and its results stay as they are. These rules are not changed after the results are in.

- **Reader:** the new one (`near_dup=True`). Meridian gives 225 report photos.
- **Two galleries, both reported:**
  - **Meridian:** the 225 Meridian report photos.
  - **Meridian + distractors (decides):** the 225 plus every photo the new reader keeps in `barrett_2021`, `gw_middle_2021`, `jh_johnson_2018`, `lyles_crouch_2021`, `mpd4d_2014`, `mpd5d_2014`, `one_judiciary_2014` and `transportation_2021` (about 720). Payne is left out, because the decoys are edited Payne photos. `mpd5d_2021` has no photos. Any distractor that is the same picture as one of the 20 negatives (same `source_sha256` or 32x24 grayscale correlation above 0.95) is removed, so a negative can't find itself.
- **Query photos:** the same as Test 1. Calibration is `set_1` of aligned, mild and hard, plus the same 20 negatives (`results/test1/negatives.txt`). Scored is `set_2` and `set_3` of all three levels. Dates are ignored.
- **A pick is right** when a real photo gets a Meridian report photo that is the same picture as the answer key's (its `source_sha256s` hold the key photo's hash, or 32x24 grayscale correlation above 0.95, or `also_matches`), or when a decoy or negative gets "no match". A distractor is always wrong.
- **Embedders:** clip, dinov2, megaloc and **SigLIP 2** (`google/siglip2-so400m-patch14-384`, Apache 2.0). Each one gets its own cutoff per gallery, set on the calibration photos by the Test 1 rule (most right picks, midpoint of the tied range).
- **Best embedder:** the highest top-5 rate on the scored mild+hard real photos in the distractor gallery. Ties go to top-1, then to AUROC.
- **Pickers on the best embedder's top 5 (distractor gallery):**
  - the first choice;
  - LightGlue (DISK), with its own cutoff on the calibration photos;
  - **Luna** (`gpt-6-luna`), the VLM in the pass rule;
  - **Qwen3.5 4B**, run locally in Ollama (`qwen3.5:4b`), thinking off.
  - Both VLMs get Test 1's `VLM_PROMPT` and schema unchanged, with the same five candidates in rank order. An invalid answer is asked once more. A second invalid answer counts as "no match".
- **Pass rule (unchanged from Test 1),** judged on the scored mild+hard photos in the distractor gallery. A free option (the first choice or LightGlue) passes at 90% or more right and no more than 5 points behind Luna. If both pass, the one with more right picks wins; a tie goes to the first choice. Qwen 4B is reported beside them; it does not change the rule.
- **Extra measures:**
  - **No-match AUROC** for each embedder and gallery, on the top-1 cosine, over all 266 query photos. The positives are the real photos whose top 1 is right; the negatives are the decoys and the 20 negatives. It is computed on calibration photos too, and labelled so.
  - **95% intervals:** a bootstrap over scenes (the 26 report items, each decoy its own unit), 2000 draws, seed 0, percentile method, for top-1, top-5 and each picker's rate on scored mild+hard.
  - **Time:** seconds to embed the gallery, seconds per query photo for each embedder and for LightGlue, seconds per VLM call.
  - **Peak GPU memory** for each torch model (`torch.cuda.max_memory_allocated`), and Ollama's reported model size for Qwen.
- **Calls and cost:** Luna gets one call per scored photo (162), plus the retries above, capped at 200 calls. The cost is shown and a go-ahead is given before the Luna part runs. Qwen is local and costs nothing. Everything slow is cached in `runs/test1b_cache/`, so a re-run makes no calls.

### Test 2 rules (fixed before running, 2026-11-30)

These settle what the list above leaves open. They are not changed after the results are in.

- **Model:** Luna (`AZURE_OPENAI_CHAT_DEPLOYMENT`) for this run. Claude Sonnet 5.5 and Qwen are run later with the same rules, once their deployment names are known.
- **Photos:** all 9 sets: `set_1`-`set_3` of aligned, mild and hard. That's 234 real photos and 12 decoys. Each set is one pipeline run, because each set has one photo of every report photo.
- **Runs:** the whole tool (`pipeline.run`, MegaLoc, the first choice, the Test 1 cutoff, verdicts on, dates as the pipeline reads them) runs **3 times** on every set. Same prompt, default model settings.
- **Matching score:** as in Test 1, on `set_2` and `set_3` only, because `set_1` set the cutoff.
- **Verdict score** (the main number): on real photos whose match is right, a verdict is right when it equals `expected_verdict`. `cant_tell` counts as wrong. Report **accuracy** and **balanced accuracy** (the mean of the recall for same, worse and repaired), by level and by edit type, for each run and as a mean over the 3 runs.
- **Baseline:** always answering "same", scored on the same photos. That gives the same accuracy as the share of "same" photos, and a balanced accuracy of 33.3%.
- **End-to-end score:** for every photo in all 9 sets, the tool is right when a real photo gets the right match and the right verdict, or when a decoy gets "no match" or `same_item` "no" or "unsure".
- **Consistency:** the share of real photos with a right match whose 3 verdicts are all the same. Also the accuracy of the majority verdict (a 3-way split counts as wrong).
- **Wrong-photo check:** every real photo in `set_2` and `set_3` of all levels (156) is given, on purpose, the report photo MegaLoc ranks highest **outside** its right group (the most similar wrong photo). This happens once, through `verdict.get_verdict` with that report photo's page text. The model **noticed** if `same_item` is "no" or "unsure", or the verdict is `cant_tell`. Report the noticed rate, by level. Decoys that pass matching are reported the same way.
- **Cost and time:** tokens in and out, and seconds per verdict call, from the recorded usage. Report the mean per item and per full report (26 items). Turn tokens into dollars with Luna's list price per million tokens, written in the results as a constant. If the price isn't known, report tokens and leave dollars blank. Compare with about $10,000 for a new assessment.
- **No pass rule.** Test 2 measures; it doesn't pick anything.

### Test 1 rules (fixed before running, 2026-11-30)

These settle what the list above leaves open. They are not changed after the results are in.

- **Gallery:** all report photos the reader finds in the Meridian PDF (453), not only the 51 in `data/old_photos/`.
- **Calibration photos:** `set_1` of all three levels (aligned, mild, hard; 26 real photos and 2 or 3 decoys each), plus **20 negatives**: unedited outdoor report photos of other schools, picked at random (fixed seed) from `data/old_photos/` of the other reports. Payne is left out, because the decoys are edited Payne photos. Dates are ignored in Test 1.
- **Scored photos:** `set_2` and `set_3` of all three levels. None of them is used for calibration.
- **A pick is right** when a real photo gets a report photo that is the same picture as the answer key's (same `source_sha256`, 32x24 grayscale correlation above 0.95, or `also_matches`), or when a decoy gets "no match". Wrong otherwise, including "no match" for a real photo.
- **Cutoff:** for each embedder (with the first choice) and for LightGlue, the cutoff is the value that gives the most right picks on the calibration photos. On a tie, it's the midpoint of the tied range. The VLM has no cutoff; it answers "none" itself.
- **Best embedder:** the one with the highest top-5 rate on the scored mild and hard photos (the right report photo is anywhere in its top 5). A tie goes to the higher first-choice accuracy. Only the best embedder's top 5 goes on to step 2.
- **Step 2:** the first choice, LightGlue (DISK) and the VLM (Luna) each pick from the best embedder's top 5, on the same photos.
- **Pass rule:** it's judged on the **scored mild and hard photos together**. They stand in for field photos, because the aligned copies share most of their pixels with the report photo. A free option passes if it is at least 90% right and no more than 5 points behind the VLM. If both pass, the free option with more right picks wins (on a tie, the first choice, because it's cheaper). Aligned results are reported too, but they don't decide anything.
- **After the test:** the pipeline's default embedder, picker and cutoffs are set from these results.
