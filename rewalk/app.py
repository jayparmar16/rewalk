"""The local web app: python -m rewalk.app  (http://127.0.0.1:8000). One user, no login."""
import argparse
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import pipeline

PHOTO_SUFFIXES = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
now = lambda: datetime.now().isoformat(timespec="seconds")  # noqa: E731


def safe_name(filename, taken):
    """Base name only, no odd characters, never a Windows device name, and unique among `taken` (lowercase names)."""
    base = re.sub(r"[^\w.\- ]", "_", re.split(r"[\\/]", filename or "")[-1]).strip(". ")[:100] or "photo"
    stem, dot, suffix = base.rpartition(".")
    stem, suffix = (stem, "." + suffix) if dot else (suffix, "")
    if stem.split(".")[0].strip().upper() in RESERVED:  # CON, CON .jpg and CON.tar.jpg are all the device
        stem = "_" + stem
    name, n = stem + suffix, 1
    while name.lower() in taken:
        n += 1
        name = f"{stem}_{n}{suffix}"
    taken.add(name.lower())
    return name


def save_upload(upload, dest):
    with open(dest, "wb") as f:
        shutil.copyfileobj(upload.file, f)


def make_app(runs=Path("runs")):
    runs = Path(runs)
    runs.mkdir(exist_ok=True)
    live = {}  # run id -> status dict of runs started by this process (the file has the rest)
    # ponytail: one worker because there is one GPU, so runs queue. Add workers (or a real job queue) only with more GPUs.
    pool = ThreadPoolExecutor(max_workers=1)
    app = FastAPI(title="Re-Walk")

    @app.middleware("http")
    async def same_origin_only(request: Request, call_next):
        # A web page you visit could post to localhost; browsers send Origin on such posts, so refuse one that isn't this app's own.
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cross-site request refused."}, status_code=403)
        return await call_next(request)

    def save(rid):
        (runs / rid / "status.json").write_text(json.dumps(live[rid], indent=1), encoding="utf-8")

    def counts(d):
        try:
            res = json.loads((d / "results.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return {k: len(res[k]) for k in ("replaced", "set_aside", "no_match")}

    def info(d):
        """What the home page shows about a run folder. Runs without status.json (made by the CLI) are shown from results.json."""
        try:
            st = json.loads((d / "status.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            st = None
        if d.name in live:
            st = live[d.name]
        if st is None:  # ponytail: re-reads results.json of CLI runs on every poll; write a status.json once if that gets slow
            try:
                res = json.loads((d / "results.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
            st = {"state": "done", "created": res["created"], "pdf": res["pdf"], "options": res["settings"], "counts": counts(d), "progress": []}
        return {"id": d.name, **st}

    for f in runs.glob("*/status.json"):  # a run still queued or running when the app stopped will never finish
        try:
            st = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:  # cut off by a kill in the middle of a write; the home page leaves the run out
            continue
        if st["state"] in ("queued", "running"):
            st.update(state="failed", error="interrupted: the app stopped", finished=now())
            f.write_text(json.dumps(st, indent=1), encoding="utf-8")

    def work(rid, opts):
        st, d = live[rid], runs / rid
        st.update(state="running", started=now())
        save(rid)

        def progress(msg):
            st["progress"].append(msg)
            save(rid)

        try:
            pipeline.run(d / "inputs" / "report.pdf", d / "inputs" / "photos", d, report_date=opts["report_date"] or None,
                         embedder=opts["embedder"], picker=opts["picker"], verdicts=opts["verdicts"], progress=progress)
            st.update(state="done", counts=counts(d))
        except Exception as err:
            st.update(state="failed", error=str(err) or type(err).__name__)
        st["finished"] = now()
        save(rid)

    @app.post("/api/runs")
    def start_run(pdf: UploadFile = File(...), photos: list[UploadFile] = File([]), report_date: str = Form(""),
                  embedder: Literal["clip", "dinov2", "megaloc"] = Form("dinov2"),
                  picker: Literal["first", "lightglue", "vlm"] = Form("first"), verdicts: bool = Form(True)):
        # ponytail: no upload size limit (localhost, one user). Add one if this is ever exposed.
        if report_date:
            try:
                date.fromisoformat(report_date)
            except ValueError:
                raise HTTPException(400, "The report date must look like 2018-03-14.")
        if not (pdf.filename or "").lower().endswith(".pdf"):
            raise HTTPException(400, "Choose the report as a .pdf file.")
        photos = [p for p in photos if Path(p.filename or "").suffix.lower() in PHOTO_SUFFIXES]  # skips .DS_Store and the like
        if not photos:
            raise HTTPException(400, "Choose at least one photo (.jpg, .jpeg, .png, .heic or .heif).")
        stamp, n = datetime.now().strftime("%Y-%m-%d_%H%M%S"), 1
        while True:  # mkdir is atomic, so two uploads in the same second get different ids
            rid = stamp if n == 1 else f"{stamp}_{n}"
            try:
                (runs / rid / "inputs" / "photos").mkdir(parents=True)
                break
            except FileExistsError:
                n += 1
        inputs, taken = runs / rid / "inputs", set()
        save_upload(pdf, inputs / "report.pdf")
        for p in photos:
            save_upload(p, inputs / "photos" / safe_name(p.filename, taken))
        opts = {"report_date": report_date, "embedder": embedder, "picker": picker, "verdicts": verdicts}
        live[rid] = {"state": "queued", "created": now(), "pdf": safe_name(pdf.filename, set()), "options": opts, "progress": []}
        save(rid)
        pool.submit(work, rid, opts)
        return {"id": rid}

    @app.get("/api/runs")
    def list_runs():
        rows = [r for d in runs.iterdir() if d.is_dir() and (r := info(d))]
        for r in rows:  # the list only needs the last message; /api/runs/<id> has all of them
            r["progress"] = r["progress"][-1:]
        # ponytail: the page polls this once a second; if there are hundreds of runs, add paging or only poll the active one.
        return sorted(rows, key=lambda r: r["created"], reverse=True)

    @app.get("/api/runs/{rid}")
    def run_status(rid: str):
        d = next((d for d in runs.iterdir() if d.name == rid and d.is_dir()), None)  # never builds a path from user text
        if d is None or (st := info(d)) is None:
            raise HTTPException(404, "No such run.")
        return st

    @app.get("/")
    def home():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    app.mount("/runs", StaticFiles(directory=runs), name="runs")
    return app


if __name__ == "__main__":
    import uvicorn
    ap = argparse.ArgumentParser(description="Re-Walk web app (localhost only).")
    ap.add_argument("--port", type=int, default=8000)
    uvicorn.run(make_app(), host="127.0.0.1", port=ap.parse_args().port)
