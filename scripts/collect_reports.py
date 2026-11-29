#!/usr/bin/env python3
"""Download each condition report into its own folder and record a fingerprint.

Run from anywhere with: python3 -I scripts/collect_reports.py <project_root>

Writes:
  data/reports/<report_id>/report.pdf
  data/reports/manifest.csv  (report_id, url, downloaded_at, bytes, sha256)

A report that is already on disk is not downloaded again. Its hash is compared
with the manifest, so a changed file is reported as an error.
"""
import csv
import datetime
import hashlib
import pathlib
import sys
import urllib.request

DGS = "https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/"
ACPS = "https://www.acps.k12.va.us/fs/resource-manager/view/"

REPORTS = {
    # Core buildings
    "meridian_2018": DGS + "Meridian%20PCS%20-%20Final%20Report%202018.pdf",
    "mpd5d_2014": DGS + "Attachment%20A3%20-%20Comprehensive%20Facility%20Condition%20Assessment_0.pdf",
    "mpd5d_2021": DGS + "Attachment%20J.4%20-%20Facility%20Condition%20Assessment%20.pdf",
    "one_judiciary_2014": DGS + "Attachment%20A1%20-MBB%20Condition%20Assessment%20Report%202014.pdf",
    "barrett_2021": ACPS + "6ea1575b-a21d-48a6-bf95-13c297d2d524",
    "lyles_crouch_2021": ACPS + "959ab301-7a45-402d-b98b-13a456e89334",
    # Backups
    "gw_middle_2021": ACPS + "63353a9b-fb5f-4167-aa3f-432010611c5b",
    "jh_johnson_2018": DGS + "John%20Hayden%20Johnson%20Middle%20School-Final%20Report%201.pdf",
    "payne_2018": DGS + "Payne%20Elementary%20School%20-%20Final%20Report.pdf",
    "mpd4d_2014": DGS + "Attachment%20A3%20-%20Comprehensive%20Facility%20Condition%20Assessment.pdf",
    "transportation_2021": ACPS + "0769e7ff-1678-48f6-a876-aa4242e6e4d8",
}

FIELDS = ["report_id", "url", "downloaded_at", "bytes", "sha256"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = r.read()
    if data[:4] != b"%PDF":
        raise ValueError(f"not a PDF: starts with {data[:12]!r}")
    dest.write_bytes(data)


def main(root):
    reports_dir = pathlib.Path(root) / "data" / "reports"
    manifest_path = reports_dir / "manifest.csv"
    known = {}
    if manifest_path.exists():
        with open(manifest_path, newline="") as f:
            known = {row["report_id"]: row for row in csv.DictReader(f)}

    failures = 0
    for report_id, url in REPORTS.items():
        folder = reports_dir / report_id
        folder.mkdir(parents=True, exist_ok=True)
        pdf = folder / "report.pdf"
        try:
            if not pdf.exists():
                fetch(url, pdf)
                known[report_id] = {
                    "report_id": report_id,
                    "url": url,
                    "downloaded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                    "bytes": pdf.stat().st_size,
                    "sha256": sha256(pdf),
                }
                status = "downloaded"
            elif report_id in known and known[report_id]["sha256"] != sha256(pdf):
                status = "HASH MISMATCH"
                failures += 1
            else:
                status = "already present, hash ok"
            print(f"{report_id:22s} {pdf.stat().st_size/1e6:6.1f} MB  {status}")
        except Exception as e:
            print(f"{report_id:22s} FAILED: {e}")
            failures += 1

    with open(manifest_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for report_id in REPORTS:
            if report_id in known:
                w.writerow(known[report_id])
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
