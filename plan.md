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
  - Images that appear on 3 or more pages are dropped as logos.
  - Identical images are merged, keeping their page list.
  - The black-image (soft mask) and CMYK bugs are fixed.
  - No item parsing: the verdict gets the text of the photo's page as context.
- **Report date:** read from the PDF; `--report-date` overrides it. Stop with an error if neither gives a date.
- **Photo date:** stored date only. Photos with no date, or older than the report, are set aside.
- **Matching:** run locally. Embedding retrieval (CLIP ViT-L/14 baseline, DINOv2 ViT-B/14, MegaLoc), then the top 5 are re-checked by LightGlue (DISK) or the VLM. DINOv2 is the default until Test 1 decides. The newest photo per report photo wins.
- **Verdict:** `{same_item: yes/no/unsure, verdict: same/worse/repaired/cant_tell, reason: one line}`.
- **Models:** use **gpt-5.6-luna** for everything first (verdicts and the Test 1 VLM). Its endpoint and key are separate from the image model's (`AZURE_OPENAI_CHAT_*` in `.env`). Once everything works with Luna, try others: Claude Sonnet 5.5 and Qwen are both on the same Azure resource as the image model. The "sol" models need a different set of credentials; ask the user when they're needed.
- **Test 1:** set the no-match cutoff on `set_1` plus about 20 unedited photos of other schools, and score on `set_2` and `set_3`, plus v3 once it exists. The pass rule stays: at least 90% right, and no more than 5 points behind the VLM.
- **Test 2:** as in the plan, with Luna first.
- **Machine:** the work moves to the user's PC (RTX 3080 10 GB, 32 GB RAM, 200+ GB free). Use Python 3.12 or 3.13 with uv (`pyproject.toml`), because PyTorch has no 3.15 wheels.
- **Milestones:**
  1. The package and notebook. **Done 2026-11-29.**
  2. The FastAPI app. **Done 2026-11-30.**
  3. Test 1, its harness and its run.
  4. Test 2, its harness and its run.
- **Agents:** Claude plans. Two Sonnet 5.5 subagents at high effort do the work: a developer, who writes simple code and small pytest tests with a fake model, and a verifier, who runs the tests and a real run, checks the code against these requirements, and updates `README.md` and `plan.md`. Azure calls are allowed.
- **Docs:** only `README.md` and `plan.md`.
- **Git:** a baseline commit on `master`; development happens on a `platform` branch. Nothing is pushed anywhere, because the report photos stay private.

### Milestone 1: done (2026-11-29)

The package, the CLI, the notebook and the tests are built and checked. `uv run pytest -q` passes (10 tests). `README.md` has setup, flags and the run-folder layout.

- **Code:** `rewalk/` has `pdf.py`, `photos.py`, `match.py`, `llm.py`, `verdict.py`, `web_report.py` and `pipeline.py`; the CLI is `python -m rewalk`. `scripts/build_pipeline_notebook.py` copies the module code into `notebooks/pipeline.ipynb` (the notebook runs end to end).
- **New deps:** `torch` and `torchvision` (from the `pytorch-cu128` index), `transformers`, `lightglue` (from GitHub), `pillow-heif`. `lightglue` needs git on PATH.
- **OpenAI client:** the plain `OpenAI` class with `base_url = <scheme>://<host>/openai/v1/` (taken from `AZURE_OPENAI_CHAT_ENDPOINT`, so any path on it is ignored), `api_key` from `AZURE_OPENAI_CHAT_API_KEY`, and `model` = the deployment name. There's no `AzureOpenAI` class and no `api-version`. Answers use strict `json_schema`.
- **Provisional no-match cutoffs** (eyeballed on one `set_1` run; Test 1 sets the real ones): `first` picker, cosine similarity of the top 1: clip 0.75, dinov2 0.41, megaloc 0.30. `lightglue` picker: 30 matched points after RANSAC (wrong pairs reached 15). The `vlm` picker has no cutoff; the VLM answers 0.
- **Quick `set_1` results** (28 photos: 26 real, 2 decoys; `first` picker, top 1 only): dinov2 got 25 of 26 right and rejected 1 of 2 decoys; megaloc got 26 of 26 and rejected 2 of 2; clip got 23 of 26 and rejected 0 of 2.
- **Verdicts on `set_1`** (dinov2, Luna, 26 calls, about 80 seconds in all): 18 of 25 right on correctly matched photos. Worse 7 of 7, same 8 of 9, repaired 3 of 9 (6 called "same", 1 same called "repaired"). The one decoy that got through to the verdict was called `cant_tell` with `same_item: no`. The subtle repaired edits are where it fails.
- **Near-duplicate report photos.** The reader finds 453 images on the Meridian PDF, not 51. It merges only byte-identical images, so the PDF's recompressed copies of the same picture stay as separate report photos with different `source_sha256`. Test 1 scoring must credit a match to any report photo that is the same picture as the answer key's. The developer used a 32x24 grayscale correlation above 0.95 (plus a `source_sha256` match against `data/old_photos/meridian_2018/`).
- **Report-reader facts for the other PDFs:** the PDF metadata date is wrong on `mpd4d_2014` and `mpd5d_2014`, so use `--report-date` for those. `mpd5d_2021` is scanned and gives 0 photos; with 0 report photos every usable new photo goes to "no match".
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
- **UI checked in a real browser (Edge through Playwright, 2026-11-30):** upload of the PDF and `set_1` folder, progress, reload mid-run, finished run, `report.html` (507 images, 0 broken), the no-PDF, no-photo and no-date errors all worked. Fixed: the log box showed the oldest lines, not the newest; `/favicon.ico` gave a 404. Left (cosmetic): a missing PDF shows only the browser's own "Please select a file" bubble; the report has no link back to the runs list; the form keeps its files after a start; the report's "no new photo" list includes the PDF's logos.

### Next steps: milestone 3, Test 1 (the harness and the run)

Build the harness in the package (or `scripts/`), then run it. What Test 1 needs, from the decisions above:

1. **Models:** CLIP ViT-L/14 (baseline), DINOv2 ViT-B/14 and MegaLoc, each as the top-5 retriever; then the final pick three ways: the first choice, LightGlue (DISK), and the VLM (Luna).
2. **No-match cutoff:** set it on `set_1` plus about 20 unedited photos of other schools, for each model. The provisional numbers in `README.md` get replaced.
3. **Scoring:** on `set_2` and `set_3`, plus the v3 `mild` and `hard` sets. Report right-match rates by level (aligned, mild, hard) and by edit type, top 1 and top 5.
4. **Near-duplicates:** the reader keeps recompressed copies as separate report photos, so credit a match to any report photo that is the same picture as the answer key's (32x24 grayscale correlation above 0.95, or the same `source_sha256`; the `also_matches` column too). Decoys should end as "no match".
5. **Pass rule:** a free option (first choice or LightGlue) passes if it is at least 90% right and no more than 5 points behind the VLM, on the scored photos. Fix these numbers before running.
6. Then milestone 4: Test 2, with Luna first.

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
