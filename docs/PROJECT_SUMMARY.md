# Re-Walk: project summary
## The problem

A Property Condition Assessment (PCA) is an engineer's report on the state of a building. It is a PDF with dozens of photos, one for each deficiency found, such as a cracked wall or a rusted pipe. A year or two later, the engineer walks the property again (a "re-walk"), takes new photos, and updates the report. Today that is manual work. For each of 25 to 70 photos, the engineer must find the old photo in the PDF, find the new photo of the same spot, decide whether the item got worse or was repaired, and swap the image.

## What the app does

You give Re-Walk two things: the PCA report from the last visit (a PDF), and a folder with the photos from this visit. It then:

1. reads the PCA report and extracts every photo, the page it is on, and the report text around it;
2. leaves out new photos that are older than the report;
3. matches each report photo to the new photo that shows the same place;
4. asks an AI model to compare the old and new photo and answer **same, worse, repaired, or can't tell**, with a one-line reason;
5. sorts the result into **Needs you** (a weak match, or the AI saw no change or was unsure) and **Looks fine**;
6. lets the engineer confirm or override each photo with the keyboard, then writes an **updated PCA PDF** with the new photos in place and a change list on the last page. The original PDF is never changed.

Nothing is stored in the cloud. The only things sent to the AI service are, for each item, the old photo, the new photo and the text of that report page.

![The home page: drop in the PCA report and the photos, then watch the five steps](figures/screen_home.png)

The review screen has the photos to check on the left, the old and new photo in the middle (side by side, as a slider, or flipping between them), and the report page, the report text and a note on the right. The keys are A (use the new photo), K (keep the old one), W (not the same spot) and 1 to 4 (the condition).

![The review screen, showing a photo the AI called "same" in the Needs you list](figures/screen_review.png)

When the engineer says the match is wrong, the five report photos that look most like the new photo are shown, and one can be picked.

![Pressing W shows the five closest report photos](figures/screen_picker.png)

When every photo is decided, the updated PDF is built and the changes are listed, worst first.

![The finished updated report, with the change list](figures/screen_done.png)

## What the demo run achieved

The demo used the public Dallas City Hall PCA report (72 photos) and 25 new photos. The new photos were AI-edited versions of report photos, 5 each of unchanged, minor damage, moderate damage, severe damage and repaired, so every right answer is known. The whole thing was run twice on the same inputs.

| | Run 1 | Run 2 (shown above) |
|---|---|---|
| Photos matched to the right report photo | 25 of 25 | 25 of 25 |
| AI condition verdict right | 19 of 25 | 17 of 25 |
| Photos in "Looks fine" / "Needs you" | 14 / 11 | 12 / 13 |
| Wrong verdicts inside "Looks fine" | 0 | 0 |
| Wrong verdicts that landed in "Needs you" | 6 of 6 | 8 of 8 |
| AI cost and time | $0.0061, 127 s | $0.0062, 122 s |

![What the AI said about each kind of photo in Run 2](figures/fig4_demo_run.png)

Every miss was the AI saying "same" about a damaged photo, mostly small damage, and every one was in the list the engineer checks first. The same photos got a 19 and a 17, so the AI's answer on borderline photos is not stable from run to run. That is why the design sends every uncertain AI answer to the engineer first. Two runs on staged photos illustrate this and do not form a benchmark.

## The research behind the design

Each design decision was made from a test and the tests used the same kind of AI-edited photo sets (26 report items from one report, and 25 photos with 4 edits each from the Dallas report).

| Question | What we tried | Result | Decision in the app |
|---|---|---|---|
| Which model finds the matching photo? | MegaLoc, DINOv2, SigLIP 2 and CLIP, searching a gallery with 701 extra photos from other reports | right photo ranked first for 104, 87, 84 and 67 of 104 | **MegaLoc** |
| Is a second step needed to accept or reject the match? | A geometry check (LightGlue), local vision models, a cloud vision model | none beat MegaLoc's top choice with a score cutoff; local vision models got 58 to 59 of 108 right, LightGlue 71 | **Accept MegaLoc's top choice if its score is at least 0.18** (105 of 108 right); the other steps were dropped |
| Can an AI judge the change in condition? | A cloud model ("Luna") on 26 report items, 3 runs | 79% right; repairs were the weakest (57%); about $0.006 per report | Cloud model for verdicts |
| Can a small free model on a laptop do it? | 4B and 12B local models | 35% and 7% on the first test; 74 of 100 with thinking on a cleaner test, at 30 s per photo | Not used yet; kept as an option |
| Does "thinking harder" help? | Same test with reasoning on and off | +1.3 points for the cloud model, +3 for the local one | No; **how the photos are shown matters more** |
| Does the prompt matter? | "Describe each photo, then compare" | **91 of 100**, against 79 for the plain prompt | The next step; the demo ran on the older prompt |
| Do change maps and zoomed crops help? | An aligned difference map and a zoom grid | 93 against 91, inside the noise | Not used |
| How much can be approved without a look? | Ask the AI five times; flag any "same" | flagging every "same" approves 91% of photos at 1.1% error; unanimous voting approves 95% at 8.4% error | **An AI "same" goes to Needs you** |

![Finding the matching photo](figures/fig1_matching.png)

![Judging the condition](figures/fig2_verdicts.png)

![Approving by rule](figures/fig3_triage.png)

In short: matching is solved for this setting; judging small damage is the hard part; the AI misses small changes by calling them "same"; and the practical answer is to send those cases to the engineer.

## Limits

- The test photos are **AI-edited copies** of real report photos (about $14 for 125 images). Real re-walk photos, with different light and angles, are the next test. The AI "same" edit is a fresh re-draw of the photo, so "same" is left out of the verdict scores.
- Each damage category has 25 pairs, so one pair is 4 points; expect about 6 points of noise.
- Minor damage is where verdicts fail most, and a repair that looks like a repaint is often called "same".
- The 91-of-100 prompt is not in the app yet.
- New photos that match no report photo are listed but cannot yet be placed by hand.

## How it is built

A Python web app (FastAPI) with a plain HTML, CSS and JavaScript front end and no build step. PyMuPDF reads and rewrites the PDF, MegaLoc (PyTorch) matches the photos, and a vision-language model hosted on Azure gives the verdicts. It listens only on the engineer's own machine and has no login, and 199 automated tests cover the pipeline, the app and the shared browser logic.

## Team and contributions

Re-Walk was built by a team of two. The work is divided by the parts of the project.

| Team member | Parts of the project |
|---|---|
| Ritvik Panchbhaiya | The test dataset (the AI-edited photos); the end-to-end pipeline and the review app, including the updated PDF; human-in-the-loop triage; limitations and next steps |
| Jay Parmar | Photo matching (the embedder tests and the MegaLoc cutoff); verdict prompting and the reasoning tests; failure analysis; image alignment and change-map tests |

## AI use statement

| Tool | Used for |
|---|---|
| Claude Code (Anthropic) | Writing and revising the app code and its automated tests, the charts, the demo recording and video, and drafts of the README and this summary. The team directed the work and reviewed the results. |
| gpt-image-1.5 (Azure OpenAI) | Generating the AI-edited test photos (unchanged, minor, moderate, severe, repaired). The team checked each image by eye. |
| Luna (Azure OpenAI) | The vision-language model that gives the same, worse, repaired or can't tell verdicts, in the app and in the research tests. |
| Qwen 3.5 4B and Gemma 4 12B (run locally with Ollama) | Local vision-language models in the research tests. Photos stay on the computer in these runs. |
| MegaLoc, DINOv2, SigLIP 2, CLIP, LightGlue | Open vision models used as components for photo matching and the change-map tests. |
