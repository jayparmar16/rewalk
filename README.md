# Re-Walk

Re-Walk updates a Property Condition Assessment (PCA) report with the photos from a new site visit. You give it last visit's PCA report (a PDF) and a folder of this visit's photos. It matches each new photo to the report photo that shows the same spot, asks an AI model whether the item looks **same, worse, repaired or can't tell**, and builds an updated PDF once the engineer has reviewed the results. It runs as a local web app on the engineer's own computer.

## Demo

[![Re-Walk demo video: home page, review page, updated report](docs/figures/demo_poster.png)](docs/demo/rewalk-demo.mp4)

Click the picture to open the 2-minute demo (real run, silent, with captions for each page: Home, Review, Updated report).

![From two drops to a finished run](docs/demo/rewalk-demo-1-start.gif)

![Reviewing and building the updated PDF](docs/demo/rewalk-demo-2-review.gif)

## What it does

1. Reads the PCA report and extracts every photo, its page and the report text around it.
2. Sets aside new photos dated before the report.
3. Matches each report photo to the new photo of the same spot (MegaLoc, cosine top 5, cutoff 0.18).
4. Sends the old photo, the new photo and the report page text to an AI model (Luna), which returns a verdict and a one-line reason.
5. Sorts the results into **Needs you** (weak match, AI said "same", AI unsure, failed call) and **Looks fine**.
6. The engineer decides each photo with the keyboard: A uses the new photo, K keeps the old one, W picks another report photo from the top 5, 1 to 4 sets the condition.
7. Builds an **updated PCA PDF** with the new photos in place and a change list at the end. The original PDF stays unchanged.

![The review screen](docs/figures/screen_review.png)

## Results

Demo run on the public Dallas City Hall PCA report (72 photos) with 25 AI-edited new photos (5 each of unchanged, minor, moderate, severe damage and repaired), run twice:

| | Run 1 | Run 2 |
|---|---|---|
| Photos matched to the right report photo | 25 of 25 | 25 of 25 |
| AI verdict right | 19 of 25 | 17 of 25 |
| Wrong verdicts in "Looks fine" | 0 | 0 |
| Wrong verdicts in "Needs you" | 6 of 6 | 8 of 8 |
| AI cost, time | $0.0061, 127 s | $0.0062, 122 s |

Research behind the design (details in [docs/PROJECT_SUMMARY.md](docs/PROJECT_SUMMARY.md)):

| Question | Result | Decision |
|---|---|---|
| Which model finds the matching photo? | Right photo ranked first for 104 (MegaLoc), 87 (DINOv2), 84 (SigLIP 2) and 67 (CLIP) of 104, with 701 distractor photos | MegaLoc, accept its top choice at score 0.18 or higher (105 of 108 right) |
| Can an AI judge the condition? | Luna 79% right at about $0.006 per report; the describe-then-compare prompt reaches 91 of 100 | Luna for verdicts |
| How much can be approved unseen? | Flagging every AI "same" approves 91% of photos at 1.1% error | An AI "same" goes to Needs you |

![Approving by rule](docs/figures/fig3_triage.png)

## Quick start

Tested on Windows 11. You need [uv](https://docs.astral.sh/uv/) and git.

```
uv sync
uv run python -m rewalk.app
```

Open http://127.0.0.1:8000, drop in the PCA report and the photos, and press Start. The app listens on localhost only.

The AI verdict step reads three keys from a `.env` file in the project root: `AZURE_OPENAI_CHAT_ENDPOINT`, `AZURE_OPENAI_CHAT_API_KEY` and `AZURE_OPENAI_CHAT_DEPLOYMENT`. Without them, turn verdicts off in "Advanced settings" and the run still matches photos.

Command line and tests:

```
uv run python -m rewalk <report.pdf> <photos_folder>
uv run pytest -q
```

## Limits

- The test photos are AI-edited copies of real report photos. Real re-walk photos with different light and angles are the next test.
- Minor damage is where verdicts fail most, and a repair that looks like a repaint is often called "same".
- The 91-of-100 prompt (describe each photo, then compare) is tested and the app still uses the earlier prompt.
- New photos that match no report photo are listed in the report and left out of the updated PDF.

## Built with

Python, FastAPI, PyMuPDF, PyTorch (MegaLoc), an Azure-hosted vision-language model, and a plain HTML, CSS and JavaScript front end with no build step.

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

## More

- [Project summary](docs/PROJECT_SUMMARY.md) and its [PDF](docs/PROJECT_SUMMARY.pdf)
- [Technical notes](docs/TECHNICAL.md): setup details, flags, API, output files, every test
- [results/findings.md](results/findings.md): all test numbers
