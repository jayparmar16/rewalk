"""python -m rewalk <pdf> <photos_dir> [options]"""
import argparse
import sys

from .pipeline import run

ap = argparse.ArgumentParser(prog="rewalk", description="Bring a PCA report's photos up to date.")
ap.add_argument("pdf")
ap.add_argument("photos_dir")
ap.add_argument("--report-date", help="YYYY-MM-DD; overrides the date in the PDF")
ap.add_argument("--embedder", default="megaloc", choices=["clip", "dinov2", "megaloc"])
ap.add_argument("--picker", default="first", choices=["first", "lightglue", "vlm"])
ap.add_argument("--out", help="output folder (default runs/<date-time>)")
ap.add_argument("--no-verdict", action="store_true", help="skip the verdict step (no VLM calls)")
a = ap.parse_args()
try:
    run(a.pdf, a.photos_dir, a.out, report_date=a.report_date, embedder=a.embedder, picker=a.picker, verdicts=not a.no_verdict)
except ValueError as err:  # bad or missing report date: say so without a traceback
    sys.exit(f"error: {err}")
