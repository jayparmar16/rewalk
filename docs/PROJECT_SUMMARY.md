# Re-Walk: project summary

**An application project, backed by the research it needed.** Re-Walk is a working local web app. The experiments were run to decide how the app should work, not to publish a new method. Both parts are described below, with the numbers.

## The problem

A Property Condition Assessment (PCA) report is a PDF with dozens of photos of a building, one per deficiency. A year or two later, an engineer walks the property again ("re-walk"), takes new photos, and updates the report. Today that is manual: find the old photo in the PDF, find the new photo that shows the same spot, decide whether the item got worse or was repaired, swap the image, repeat for 25 to 70 photos.

## What the app does

You drop in last time's report (PDF) and a folder of this visit's photos. Re-Walk then:

1. reads the PDF and extracts every photo, its page, its position and the report text around it;
2. drops new photos that are older than the report;
3. matches each report photo to the new photo that shows the same place;
4. asks an AI model to compare the old and new photo: **same, worse, repaired, or can't tell**, with a one-line reason;
5. sorts the result into **Needs you** (weak match, or the AI saw no change or was unsure) and **Looks fine**;
6. lets the engineer confirm or override each photo with the keyboard, then writes an **updated PDF** with the new photos in place and a change list on the last page. The original PDF is never touched.

It runs only on the engineer's own machine (127.0.0.1, no login, no cloud storage); the only things sent to the AI service are, for each item, the old photo, the new photo and the text of that report page.

**Demo 1: from two drops to a finished run** (Dallas City Hall PCA report, 25 photos, about 2 minutes):

![Starting a run](demo/rewalk-demo-1-start.gif)

**Demo 2: reviewing** (side by side, slider and flip views; bulk-approve the "looks fine" photos; override one AI "same" to "worse"; build the PDF; the change list, worst first):

![Reviewing and building the updated PDF](demo/rewalk-demo-2-review.gif)

## What the demo run achieved

The 25 new photos were a mix of AI-edited versions of the report photos (5 each of unchanged, minor, moderate and severe damage, and repaired), so every right answer is known.

| | Result |
|---|---|
| Photo matching | **25 of 25** matched to the right report photo |
| AI condition verdict | **19 of 25** right (all 5 "same", 5 of 5 severe, 5 of 5 repaired, 3 of 5 moderate, 1 of 5 minor) |
| Where the 6 misses went | all 6 were "AI says same" on a damaged photo, and **all 6 were in "Needs you"**. The 14 photos in "Looks fine" were all right |
| Cost and time | 25 AI calls, 41k tokens in, 4k out, **$0.0061**, 127 s |

This is one run on staged photos, so read it as an illustration of the design, not a benchmark. The design idea is that the AI does not have to be perfect. It has to be wrong in a way the engineer is pointed at.

## The research behind the design

Each app decision was made from a test, not a guess. Full numbers: `results/findings.md` and `README.md`.

| Question | What we tried | Result | Decision in the app |
|---|---|---|---|
| Which model finds the matching photo? | MegaLoc, DINOv2, SigLIP 2, CLIP against a gallery with 701 extra photos from other reports (Test 1b) | right photo ranked first for 104, 87, 84 and 67 of 104 | **MegaLoc** |
| Is a second step needed to pick or reject the match? | LightGlue geometry check, a local VLM, a cloud VLM (Tests 1, 1b to 1f) | none beat MegaLoc's top choice with a score cutoff; the local VLMs scored 58 to 59 of 108, LightGlue 71 | **MegaLoc's #1 if its score is at least 0.18** (105 of 108 right); the other pickers were removed from the app |
| Can the AI judge condition change? | A cloud model ("Luna") on 26 report items, 3 runs (Test 2) | 79% correct; repairs the weakest (57%); about $0.006 per report | Cloud model for verdicts |
| Can a small local model do it for free? | Qwen 4B and Gemma 12B on a laptop GPU (Tests 2, 3) | 35% and 7% without reasoning; Qwen 74 of 100 with reasoning on a cleaner test set, at 30 s per photo | Not used yet; kept as an option |
| Does "thinking harder" help? | Same test, reasoning on and off (Test 3) | +1.3 points for the cloud model, +3 for the local one | No; **how the photos are shown matters more** |
| Does the prompt matter? | "Describe each photo, then compare" (Test 3b) | **91 of 100**, against 79 for the plain prompt | Next step; not in the app yet |
| Do change maps and zoom crops help? | Aligned difference map and a zoom grid (Test 4) | 93 against 91, inside the noise | Not used |
| How much can be approved without a look? | Repeat the AI call 5 times, and flag any "same" (Test 5) | flagging every "same" approves 91% of photos at 1.1% error; unanimous voting approves 95% at 8.4% error | **"AI says same" goes to Needs you** |

What the research says in short: matching is solved for this setting; judging small damage is the hard part; the AI misses small changes by calling them "same"; and the practical answer is to route those cases to the engineer instead of chasing a perfect model.

## Limits, said plainly

- The test photos are **AI-edited copies** of real report photos (about $14 for 125 images). Real re-walk photos, with different light and angles, are the next test. The AI "same" edit is a re-draw, not a copy, so "same" is not scored in the verdict tests.
- Each damage category has 25 pairs, so one pair is 4 points; expect about 6 points of noise.
- Minor damage is where verdicts fail most; repairs that look like a repaint are often called "same".
- The 91-of-100 prompt is not in the app yet, so the demo ran on the older prompt.
- Photos that match no report photo are listed but cannot yet be placed by hand.

## How it is built

Python (FastAPI) with a plain HTML/CSS/JS front end and no build step; PyMuPDF for the PDF; PyTorch and MegaLoc for matching; an Azure-hosted vision-language model for verdicts. 199 automated tests (pytest, plus a Node check of the shared browser logic). Start it with `uv run python -m rewalk.app` and open http://127.0.0.1:8000.

| Folder | What is in it |
|---|---|
| `rewalk/` | the app: `pipeline.py`, `pdf.py`, `match.py`, `verdict.py`, `pdf_update.py`, `app.py`, `static/` |
| `results/` | every test's numbers; `results/findings.md` is the one-page record |
| `data/` | the test sets and their answer keys |
| `docs/superpowers/` | the design and build plan for the review screen |
