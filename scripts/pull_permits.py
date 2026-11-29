#!/usr/bin/env python3
"""Pull DC building permits issued after each report date into data/permits.csv.

Run with: python3 -I scripts/pull_permits.py <project_root>

Addresses include the quadrant (NW, NE, SE, SW) because the same street number
can exist in more than one quadrant of DC. A permit is a lead, not proof that
work happened, so the status field is kept.
"""
import csv
import datetime
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://maps2.dcgis.dc.gov/dcgis/rest/services/FEEDS/DCRA/MapServer/"
LAYERS = {2014: 5, 2015: 25, 2016: 24, 2017: 37, 2018: 9, 2019: 8, 2020: 2, 2021: 3,
          2022: 14, 2023: 15, 2024: 16, 2025: 17, 2026: 18}
BUILDINGS = {
    "meridian_2018": ("2120 13TH ST NW", "2018-03-12"),
    "mpd5d_2014": ("1805 BLADENSBURG RD NE", "2014-10-16"),
    "one_judiciary_2014": ("441 4TH ST NW", "2014-10-15"),
    "jh_johnson_2018": ("1400 BRUCE PL SE", "2018-01-09"),
    "payne_2018": ("1445 C ST SE", "2018-01-09"),
    "mpd4d_2014": ("6001 GEORGIA AVE NW", "2014-10-15"),
}
OUTFIELDS = "PERMIT_ID,ISSUE_DATE,PERMIT_TYPE_NAME,PERMIT_SUBTYPE_NAME,APPLICATION_STATUS_NAME,FULL_ADDRESS,DESC_OF_WORK"
EXTERIOR = re.compile(
    r"roof|masonry|brick|fa[cç]ade|window|tuck|repoint|exterior|paint|paving|paver|asphalt|parking|sidewalk|"
    r"fence|canopy|retaining|ramp|solar|photovoltaic|raze|demol",
    re.I,
)
INTERIOR_ONLY = re.compile(r"\binterior\b(?!.*exterior)", re.I)
FIELDS = ["report_id", "report_date", "permit_id", "issue_date", "type", "subtype", "status",
          "address", "maybe_exterior", "description"]


def query(layer, address):
    params = urllib.parse.urlencode({
        "where": f"UPPER(FULL_ADDRESS) LIKE '{address}%'",
        "outFields": OUTFIELDS, "returnGeometry": "false", "f": "json", "resultRecordCount": 500,
    })
    req = urllib.request.Request(f"{BASE}{layer}/query?{params}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if "error" in data:
        raise RuntimeError(data["error"])
    return [f["attributes"] for f in data.get("features", [])]


def main(root):
    rows, seen = [], set()
    for report_id, (address, report_date) in BUILDINGS.items():
        for year, layer in LAYERS.items():
            for a in query(layer, address):
                issued = a["ISSUE_DATE"]
                if isinstance(issued, (int, float)):
                    issued = datetime.datetime.fromtimestamp(issued / 1000, datetime.timezone.utc).strftime("%Y-%m-%d")
                issued = str(issued)[:10]
                key = (report_id, a["PERMIT_ID"])
                if issued < report_date or key in seen:
                    continue
                seen.add(key)
                text = re.sub(r"\s+", " ", a["DESC_OF_WORK"] or "").strip()
                rows.append({
                    "report_id": report_id, "report_date": report_date, "permit_id": a["PERMIT_ID"],
                    "issue_date": issued, "type": a["PERMIT_TYPE_NAME"], "subtype": a["PERMIT_SUBTYPE_NAME"],
                    "status": a["APPLICATION_STATUS_NAME"], "address": a["FULL_ADDRESS"],
                    "maybe_exterior": "yes" if EXTERIOR.search(text) and not INTERIOR_ONLY.search(text) else "no",
                    "description": text,
                })
            time.sleep(0.1)
    rows.sort(key=lambda r: (r["report_id"], r["issue_date"]))
    out = pathlib.Path(root) / "data" / "permits.csv"
    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    for report_id in BUILDINGS:
        subset = [r for r in rows if r["report_id"] == report_id]
        print(f"{report_id:20s} permits after report={len(subset):3d} maybe exterior={sum(r['maybe_exterior'] == 'yes' for r in subset)}")
    return rows


if __name__ == "__main__":
    for r in main(sys.argv[1]):
        if r["maybe_exterior"] == "yes":
            print(f"  {r['report_id']:18s} {r['issue_date']} {r['permit_id']:12s} {r['status']:12s} {r['description'][:105]}")
