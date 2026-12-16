# Re-Walk

Re-Walk updates a Property Condition Assessment (PCA) report with the photos from a new site visit. It runs as a local web app on your own computer.

## Demo

**[Watch the 2-minute demo video](https://github.com/jayparmar16/rewalk/raw/platform/docs/demo/rewalk-demo.mp4)** (MP4 download)

![From two drops to a finished run](docs/demo/rewalk-demo-1-start.gif)

![Reviewing and building the updated PDF](docs/demo/rewalk-demo-2-review.gif)

## What it does

1. You give it last visit's PCA report (a PDF) and a folder of this visit's photos.
2. It matches each report photo to the new photo of the same spot.
3. An AI model says whether each item looks **same, worse, repaired or can't tell**.
4. You review the results. The uncertain ones are listed first.
5. It builds an updated PDF with the new photos and a list of changes. The original stays unchanged.

## Setup

Tested on Windows 11. You need [git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/).

```
git clone https://github.com/jayparmar16/rewalk
cd rewalk
uv sync
uv run python -m rewalk.app
```

Open http://127.0.0.1:8000, drop in the report and the photos, and press Start.

For the AI verdicts, add a `.env` file in the project folder with `AZURE_OPENAI_CHAT_ENDPOINT`, `AZURE_OPENAI_CHAT_API_KEY` and `AZURE_OPENAI_CHAT_DEPLOYMENT`. Without it, turn verdicts off in "Advanced settings"; photo matching still works.
