"""The local web app: python -m rewalk.app  (http://127.0.0.1:8000). One user, no login."""
import argparse
import csv
import io
import json
import os
import re
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import pdf_update, pipeline
from .verdict import VERDICT

PHOTO_SUFFIXES = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
# ponytail: one fixed ceiling for a whole upload (PDF + photos). FastAPI refuses a bigger body with 413, by Content-Length
# and again while reading, so a lying or missing Content-Length can't get past it. Raise it if one run ever needs more.
MAX_UPLOAD_BYTES = 4 * 1024**3
# ponytail: Starlette's default is 1000 files; a site walk can have more. 5000 photos is plenty for one report.
MAX_PHOTOS = 5000
HOSTS = ("127.0.0.1", "localhost")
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


def is_photo(filename):
    """A photo by its extension. macOS "._x.jpg" files are AppleDouble metadata, never photos, so they are skipped like .DS_Store."""
    name = re.split(r"[\\/]", filename or "")[-1]
    return not name.startswith("._") and Path(name).suffix.lower() in PHOTO_SUFFIXES


def write_json(path, data):
    """Write to a temp file in the same folder, then swap it in, so a reader never sees half a file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, path)


class Review(BaseModel):
    """One reviewer decision. `clear` takes the review away. Field checks that need results.json are in the endpoint."""
    report_photo: str
    status: Literal["accepted", "changed", "wrong_match", "clear"]
    verdict: str | None = None
    match: str | None = None  # a report photo id from the row's top 5, or "none"
    note: str = Field("", max_length=2000)


def csv_cell(x):
    """A text cell that starts with = + - @ (or a tab or CR) is a formula to Excel; a leading ' makes it text."""
    x = "" if x is None else x
    return "'" + x if isinstance(x, str) and x[:1] in ("=", "+", "-", "@", "\t", "\r") else x


def save_upload(upload, dest):
    with open(dest, "wb") as f:
        shutil.copyfileobj(upload.file, f)


def make_app(runs=Path("runs"), port=None):
    """`port` is the one the app was started on; with no port, the bare host names are accepted."""
    runs = Path(runs)
    runs.mkdir(exist_ok=True)
    live = {}  # run id -> status dict of runs started by this process (the file has the rest)
    # ponytail: one worker because there is one GPU, so runs queue. Add workers (or a real job queue) only with more GPUs.
    pool = ThreadPoolExecutor(max_workers=1)
    app = FastAPI(title="Re-Walk", max_body_size=MAX_UPLOAD_BYTES, form_limits={"max_files": MAX_PHOTOS + 1, "max_fields": MAX_PHOTOS + 20})
    app.state.pool = pool  # so tests can shut it down
    hosts = {f"{h}:{port}" if port else h for h in HOSTS}

    @app.middleware("http")
    async def same_origin_only(request: Request, call_next):
        # DNS rebinding: a web page can point its own name at 127.0.0.1 and then talk to this app; its Host is that name.
        if request.headers.get("host") not in hosts:
            return JSONResponse({"detail": "Unknown Host."}, status_code=403)
        # A web page you visit could post to localhost; browsers send Origin on such posts, so refuse one that isn't this app's own.
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cross-site request refused."}, status_code=403)
        return await call_next(request)

    def save(rid):
        write_json(runs / rid / "status.json", live[rid])

    def counts(d):
        try:
            res = json.loads((d / "results.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return {k: len(res[k]) for k in ("replaced", "set_aside", "no_match")}

    def info(d):
        """What the home page shows about a run folder. Runs without status.json (made by the CLI) are shown from results.json."""
        st = live.get(d.name)  # not read from disk: the worker may be swapping the file in right now
        if st is None:
            try:
                st = json.loads((d / "status.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        if st is None:  # ponytail: re-reads results.json of CLI runs on every poll; write a status.json once if that gets slow
            try:
                res = json.loads((d / "results.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
            st = {"source": "cli", "state": "done", "created": res["created"], "pdf": res["pdf"], "options": res["settings"], "counts": counts(d), "progress": []}
        return {"id": d.name, **st}

    for f in runs.glob("*/status.json"):  # a run still queued or running when the app stopped will never finish
        try:
            st = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:  # cut off by a kill in the middle of a write; the home page leaves the run out
            continue
        if st["state"] in ("queued", "running"):
            st.update(state="failed", error="interrupted: the app stopped", finished=now())
            write_json(f, st)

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
                  embedder: Literal["clip", "dinov2", "megaloc"] = Form("megaloc"), verdicts: bool = Form(True)):
        if report_date:
            try:
                date.fromisoformat(report_date)
            except ValueError:
                raise HTTPException(400, "The report date must look like 2018-03-14.")
        if not (pdf.filename or "").lower().endswith(".pdf"):
            raise HTTPException(400, "Choose the report as a .pdf file.")
        photos = [p for p in photos if is_photo(p.filename)]  # skips .DS_Store, ._x.jpg and the like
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
        opts = {"report_date": report_date, "embedder": embedder, "picker": "first", "verdicts": verdicts}  # ponytail: the only picker now (Tests 1b, 1f); lightglue and vlm stay in match.py for the test scripts
        live[rid] = {"source": "app", "state": "queued", "created": now(), "pdf": safe_name(pdf.filename, set()), "options": opts, "progress": []}
        save(rid)
        pool.submit(work, rid, opts)
        return {"id": rid}

    @app.get("/api/runs")
    def list_runs():
        rows = [r for d in runs.iterdir() if d.is_dir() and (r := info(d))]
        for r in rows:  # the list only needs the last message; /api/runs/<id> has all of them
            r["progress"] = r["progress"][-1:]
            if r["state"] == "done":  # the home page shows "reviewed N of M"
                r["reviewed"] = len(read_reviews(runs / r["id"]))
        # ponytail: the page polls this once a second; if there are hundreds of runs, add paging or only poll the active one.
        return sorted(rows, key=lambda r: r["created"], reverse=True)

    @app.get("/api/runs/{rid}")
    def run_status(rid: str):
        d = next((d for d in runs.iterdir() if d.name == rid and d.is_dir()), None)  # never builds a path from user text
        if d is None or (st := info(d)) is None:
            raise HTTPException(404, "No such run.")
        return st

    def done_run(rid):
        """(folder, results) of a finished run. Never builds a path from user text."""
        d = next((d for d in runs.iterdir() if d.name == rid and d.is_dir()), None)
        if d is None or (st := info(d)) is None:
            raise HTTPException(404, "No such run.")
        if st["state"] != "done":
            raise HTTPException(409, "The run is not done yet.")
        try:
            return d, json.loads((d / "results.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise HTTPException(409, "The run has no results.")

    def read_reviews(d):
        try:
            return json.loads((d / "review.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    # ponytail: one lock for every run's review.json; it is read, changed and swapped in, so two saves can't lose each other.
    review_lock = threading.Lock()

    @app.get("/api/runs/{rid}/review")
    def get_review(rid: str):
        d, _ = done_run(rid)
        return read_reviews(d)

    @app.post("/api/runs/{rid}/review")
    def post_review(rid: str, r: Review):
        d, res = done_run(rid)
        row = next((x for x in res["replaced"] if x["report_photo"] == r.report_photo), None)
        if row is None:
            raise HTTPException(400, "That photo was not replaced in this run.")
        if (r.status == "changed") != (r.verdict is not None) or r.verdict not in (None, *VERDICT):
            raise HTTPException(400, f"A changed review needs a verdict (one of {', '.join(VERDICT)}); the others must not have one.")
        if r.match is not None and r.status != "wrong_match":
            raise HTTPException(400, "Only a wrong_match review can name a match.")
        if r.match not in (None, "none", *(t["id"] for t in row.get("top", []))):
            raise HTTPException(400, "The match must be one of the row's candidates, or none.")
        with review_lock:
            reviews = read_reviews(d)
            if r.status == "clear":
                reviews.pop(r.report_photo, None)
            else:
                reviews[r.report_photo] = {**r.model_dump(exclude={"report_photo", "status"}, exclude_none=True),
                                           "status": r.status, "at": now()}
            write_json(d / "review.json", reviews)
        return reviews.get(r.report_photo, {})

    @app.get("/api/runs/{rid}/export.csv")
    def export_csv(rid: str):
        d, res = done_run(rid)
        reviews, photos = read_reviews(d), {p["id"]: p for p in res["report"]["photos"]}
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["report photo", "item", "pages", "old image", "new photo", "match score", "AI same item", "AI verdict",
                    "AI reason", "needs review because", "review", "reviewer verdict", "re-picked match", "note", "reviewed at"])
        for r in res["replaced"]:
            old, v, rv = photos[r["report_photo"]], r["verdict"] or {}, reviews.get(r["report_photo"], {})
            w.writerow([csv_cell(x) for x in (
                r["report_photo"], old.get("caption", ""), ", ".join(map(str, old["pages"])), old["path"], r["name"],
                round(r["score"], 4), v.get("same_item"), v.get("verdict"), v.get("reason") or v.get("error"),
                "; ".join(r.get("flags", [])), rv.get("status", ""), rv.get("verdict"), rv.get("match"), rv.get("note"), rv.get("at"))])
        # the BOM makes Excel read it as UTF-8
        return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="rewalk_{rid}.csv"'})

    pdf_lock = threading.Lock()  # ponytail: one PDF is made at a time; it takes seconds

    @app.post("/api/runs/{rid}/pdf")
    def make_updated_pdf(rid: str):
        d, res = done_run(rid)
        photos = res["report"]["photos"]
        if not res["replaced"]:
            raise HTTPException(409, "No photo was replaced in this run, so there is nothing to update.")
        if not all("places" in p for p in photos) or "page_sizes" not in res:
            raise HTTPException(409, "This run was made before the PDF could be updated: re-run this report to make a PDF.")
        if not (d / "inputs" / "report.pdf").is_file():
            raise HTTPException(409, "The run has no copy of the report PDF.")
        plan = pdf_update.decisions(res, read_reviews(d))
        if plan["undecided"]:
            n = len(plan["undecided"])
            raise HTTPException(409, f"{n} photo{'s' if n > 1 else ''} still to decide: {', '.join(plan['undecided'][:10])}{'...' if n > 10 else ''}.")
        if plan["conflicts"]:
            raise HTTPException(409, "Two new photos were picked for one report photo: "
                                + "; ".join(f"{t} gets {' and '.join(names)}" for t, names in plan["conflicts"]) + ". Change one of them.")
        if not plan["jobs"]:
            raise HTTPException(409, "Every photo was kept, so the PDF would be the same as the original.")
        with pdf_lock:
            try:
                info = pdf_update.make_pdf(d / "inputs" / "report.pdf", d / "inputs" / "photos", res, plan["jobs"], d / "report_updated.pdf")
            except Exception as err:
                raise HTTPException(500, f"Could not make the PDF: {err}")
            info["at"] = now()
            write_json(d / "report_updated.json", info)
        return info

    @app.get("/api/runs/{rid}/pdf")
    def updated_pdf_info(rid: str):
        """When the updated PDF was made and from how many photos ({} if it was not)."""
        d, _ = done_run(rid)
        try:
            return json.loads((d / "report_updated.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    @app.get("/api/runs/{rid}/report_updated.pdf")
    def updated_pdf(rid: str):
        d, _ = done_run(rid)
        if not (d / "report_updated.pdf").is_file():
            raise HTTPException(404, "The updated PDF has not been made yet.")
        return FileResponse(d / "report_updated.pdf", media_type="application/pdf", filename=f"rewalk_{rid}_updated.pdf")

    @app.get("/")
    def home():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/runs/{rid}/review")  # declared before the /runs mount, which would otherwise answer 404 for it
    def review_page(rid: str):
        done_run(rid)  # unknown run: 404; not done: 409; the id is never turned into a path
        return FileResponse(Path(__file__).parent / "static" / "review.html")

    app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
    app.mount("/runs", StaticFiles(directory=runs), name="runs")
    return app


if __name__ == "__main__":
    import uvicorn
    ap = argparse.ArgumentParser(description="Re-Walk web app (localhost only).")
    ap.add_argument("--port", type=int, default=8000)
    port = ap.parse_args().port
    uvicorn.run(make_app(port=port), host="127.0.0.1", port=port)
