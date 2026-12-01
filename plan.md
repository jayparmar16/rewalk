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

### Next steps

What is left from the plan:

0. **Test 1b** (rules below): a harder embedder and picker comparison, with distractors from 8 other PDFs, SigLIP 2 and a local Qwen3.5 4B picker. Then the app's review round (review and sign-off, the top 5 with re-pick, the item text on cards, needs-review flags, CSV export, run cost).
1. **Other models,** with the same Test 2 rules: Claude Sonnet 5.5 and Qwen (both on the same Azure resource as the image model). The deployment names are needed from the user, and the "sol" models need other credentials. Point `AZURE_OPENAI_CHAT_*` at the new deployment, give it its own cache folder (`scripts/test2.py` caches under `runs/test2/luna/`) and update the price constants.
2. **Decide the 100 px reader rule** (see "Reader check and UI"): 150 px to 100 px with an aspect ratio of at most 3 adds 37 real photos and 4 non-photos on the 11 PDFs. The report reader itself was checked by hand on all 11 PDFs (done).
3. **Update the proposal** (scope, data, the known-changes row and the matching row; see "Proposal changes" above) and get the professor's OK.
4. **Local VLMs.** Try a local vision model (no per-call cost, no data leaves the machine) with the same Test 2 rules and compare it with Luna.
5. **Fill the `[CHECK]` notes in `LLVM-Writeup.docx`** (the numbers and claims it marks for checking). The .docx is edited by hand, not from code.
6. **Final write-up,** due Fri Dec 4. It must say that the test photos are AI-edited copies, and that the wrong-photo number is 34.6% by the rule, with the secondary reading above. Also consider whether the verdict prompt should say which item the photo is about when one picture is filed under two items.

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
