#!/usr/bin/env python3
"""Turn condition reports into data/items.csv and data/old_photos/.

Run with the project venv, from the project root:
    .venv/bin/python -I scripts/extract_items.py <project_root>

Two report layouts are handled:
  * DC reports (4tell / Hayat Brown): each item is a table, followed by its photos.
  * Alexandria reports (Bureau Veritas): numbered overview photos with captions,
    plus "Key Findings" cards. Overview photos carry no per-photo rating.

Only outdoor items are written. Re-running keeps anything people typed into the
field-work and label columns, matched on item_id.
"""
import csv
import pathlib
import re
import sys

import pymupdf

TABLE_REPORTS = {
    "meridian_2018": ("Meridian Public Charter School", "2120 13th St NW, Washington, DC", "2018-03-12", "core"),
    "mpd5d_2014": ("MPD 5th District HQ", "1805 Bladensburg Rd NE, Washington, DC", "2014-10-16", "core"),
    "one_judiciary_2014": ("One Judiciary Square", "441 4th St NW, Washington, DC", "2014-10-15", "core"),
    "jh_johnson_2018": ("John Hayden Johnson Middle School", "1400 Bruce Pl SE, Washington, DC", "2018-01-09", "backup"),
    "payne_2018": ("Payne Elementary School", "305 15th St SE, Washington, DC", "2018-01-09", "backup"),
    "mpd4d_2014": ("MPD 4th District HQ", "6001 Georgia Ave NW, Washington, DC", "2014-10-15", "backup"),
}
CARD_REPORTS = {
    "lyles_crouch_2021": ("Lyles-Crouch Traditional Academy", "530 S St Asaph St, Alexandria, VA", "2021-12-14", "core"),
    "gw_middle_2021": ("George Washington Middle School", "1005 Mount Vernon Ave, Alexandria, VA", "2021-12-14", "core"),
    "transportation_2021": ("ACPS Transportation Facility", "3540 Wheeler Ave, Alexandria, VA", "2021-12-21", "backup"),
    "barrett_2021": ("Charles Barrett Elementary", "1115 Martha Custis Dr, Alexandria, VA", "2021-12-14", "held"),
}
# A word that must appear in a Key Finding's location for it to belong to this building.
BUILDING_WORD = {
    "lyles_crouch_2021": "Lyles",
    "gw_middle_2021": "Washington",
    "transportation_2021": "Transport",
    "barrett_2021": "Barrett",
}

MACHINE_FIELDS = [
    "item_id", "report_id", "building", "address", "report_date", "role", "source_type", "page",
    "code", "component", "description", "rating", "rul_years", "quantity", "unit", "notes",
    "repair_listed", "repair_year", "repair_cost", "is_roof", "old_photo_count", "old_photos",
]
HUMAN_FIELDS = [
    "sidewalk_view", "new_photo_wide", "new_photo_matching", "new_photo_close", "new_photo_date",
    "skip_reason", "label_jay", "label_ritvik", "label_final", "evidence", "permit_ids",
]

OUTDOOR_CODE = re.compile(r"^(B20|B30|G20|G40)")
CODE = re.compile(r"^([A-Z]\d{2,4})\b\s*(.*)$")
FIELD_NAMES = {"condition", "rul", "plan type", "quantity", "unit of measure", "unit cost", "location"}
END_OF_ITEMS = re.compile(r"^\s*(A\s*P\s*P\s*E\s*N\s*D\s*I\s*X|Appendix)\b")
HEADING = re.compile(r"^[A-Z0-9&,/\-\s]+$")
FOOTER = re.compile(r"Hayat Brown|Powered by|4tell|Page \d+ of \d+|iPlan")
OUTDOOR_CAPTION = re.compile(
    r"ELEVATION|EXTERIOR|ROOF|CURTAIN WALL|PARKING|SIDEWALK|PAVE|ASPHALT|FENCE|RETAINING|POLE LIGHT|"
    r"PLAYGROUND|PLAY |CANOPY|FACADE|FAÇADE|BRICK|STOREFRONT|WINDOW|GATE|LANDSCAP|DRAINAGE|SITE ",
    re.I,
)
INDOOR_CAPTION = re.compile(r"INTERIOR|CLASSROOM|RESTROOM|OFFICE|CORRIDOR", re.I)


def clean(cell):
    return re.sub(r"\s+", " ", (cell or "")).strip()


def classify(rows):
    firsts = [r[0].lower() for r in rows if r]
    if any(r[0] == "Item" and len(r) > 1 and r[1].startswith("Description") for r in rows):
        return "item"
    if rows and rows[0][0] == "Type":
        return "repair"
    if firsts and firsts[0] in FIELD_NAMES:
        return "cont"
    return "other"


def page_events(page):
    finder = page.find_tables()
    events, boxes = [], []
    for table in finder.tables:
        # Many tables have blank spacer columns, so keep only the filled cells.
        rows = [[clean(c) for c in row if clean(c)] for row in table.extract()]
        rows = [row for row in rows if row]
        box = pymupdf.Rect(table.bbox)
        boxes.append(box)
        events.append((box.y0, classify(rows), rows))
    for info in page.get_image_info(xrefs=True):
        box = pymupdf.Rect(info["bbox"])
        if info["xref"] and box.width >= 90 and box.height >= 70:
            events.append((box.y0, "image", info["xref"]))
    for block in page.get_text("blocks"):
        if block[6] != 0:
            continue
        box = pymupdf.Rect(block[:4])
        text = clean(block[4])
        inside_table = any((box & t).get_area() > 0.5 * max(box.get_area(), 1) for t in boxes)
        if not text or inside_table or FOOTER.search(text):
            continue
        events.append((box.y0, "text", text))
    events.sort(key=lambda e: e[0])
    return events


def apply_fields(item, rows):
    for row in rows:
        if len(row) < 2:
            continue
        key = row[0].lower()
        if key in FIELD_NAMES:
            item["fields"][key] = row[1]


def parse_table_report(doc):
    items, current, finished = [], None, False
    for pno, page in enumerate(doc):
        if finished:
            break
        for _, kind, payload in page_events(page):
            if kind == "item":
                code_row = next((r for r in payload if CODE.match(r[0]) and r[0] != "Item"), None)
                if code_row is None:
                    current = None
                    continue
                match = CODE.match(code_row[0])
                current = {
                    "page": pno + 1, "code": match.group(1), "component": match.group(2),
                    "description": code_row[1] if len(code_row) > 1 else "",
                    "fields": {}, "repairs": [], "images": [], "notes": [],
                }
                apply_fields(current, payload)
                items.append(current)
            elif current is None:
                continue
            elif kind == "cont":
                apply_fields(current, payload)
            elif kind == "repair":
                for row in payload[1:]:
                    if len(row) >= 5 and CODE.match(row[0]):
                        current["repairs"].append(row)
            elif kind == "image":
                if payload not in current["images"]:
                    current["images"].append(payload)
            elif kind == "text":
                if END_OF_ITEMS.match(payload):
                    finished = True
                    break
                if payload != "Comments" and not HEADING.match(payload):
                    current["notes"].append(payload.replace("Comments ", "", 1))
    return items


def save_images(doc, xrefs, folder, stem):
    names = []
    for n, xref in enumerate(xrefs, 1):
        image = doc.extract_image(xref)
        path = folder / f"{stem}_{n}.{image['ext']}"
        path.write_bytes(image["image"])
        names.append(path.as_posix())
    return names


def table_rows(doc, report_id, meta, root):
    building, address, date, role = meta
    folder = root / "data" / "old_photos" / report_id
    folder.mkdir(parents=True, exist_ok=True)
    rows, seq = [], {}
    all_items = parse_table_report(doc)
    for item in all_items:
        if not OUTDOOR_CODE.match(item["code"]):
            continue
        seq[item["code"]] = seq.get(item["code"], 0) + 1
        stem = f"{item['code']}-{seq[item['code']]:02d}"
        photos = [str(pathlib.Path(p).relative_to(root)) for p in save_images(doc, item["images"], folder, stem)]
        fields = item["fields"]
        repairs = item["repairs"]
        rows.append({
            "item_id": f"{report_id}_{stem}", "report_id": report_id, "building": building, "address": address,
            "report_date": date, "role": role, "source_type": "rated_item", "page": item["page"],
            "code": item["code"], "component": item["component"], "description": item["description"],
            "rating": fields.get("condition", ""), "rul_years": fields.get("rul", ""),
            "quantity": fields.get("quantity", ""), "unit": fields.get("unit of measure", ""),
            "notes": " ".join(item["notes"]),
            "repair_listed": " | ".join(r[1] for r in repairs),
            "repair_year": " | ".join(r[3] for r in repairs),
            "repair_cost": " | ".join(r[4] for r in repairs),
            "is_roof": "yes" if item["code"].startswith("B30") else "no",
            "old_photo_count": len(photos), "old_photos": ";".join(photos),
        })
    return rows, len(all_items)


def caption_below(words, box):
    picked = [w for w in words
              if box.y1 - 2 <= w[1] <= box.y1 + 26 and box.x0 - 4 <= (w[0] + w[2]) / 2 <= box.x1 + 4]
    picked.sort(key=lambda w: (round(w[1] / 4), w[0]))
    return clean(" ".join(w[4] for w in picked))


def card_rows(doc, report_id, meta, root):
    building, address, date, role = meta
    folder = root / "data" / "old_photos" / report_id
    folder.mkdir(parents=True, exist_ok=True)
    rows, key_n, seen = [], 0, set()
    base = {"report_id": report_id, "building": building, "address": address, "report_date": date, "role": role}
    for pno, page in enumerate(doc):
        text = page.get_text()
        images = [i for i in page.get_image_info(xrefs=True)
                  if i["xref"] and pymupdf.Rect(i["bbox"]).width >= 90 and pymupdf.Rect(i["bbox"]).height >= 70]
        if "Key Findings" in text:
            blocks = [b for b in page.get_text("blocks") if b[6] == 0]
            for info in images:
                box = pymupdf.Rect(info["bbox"])
                beside = clean(" ".join(b[4] for b in blocks if b[0] >= box.x1 - 5 and box.y0 - 5 <= b[1] <= box.y1))
                below = clean(" ".join(b[4] for b in blocks if box.y1 - 2 <= b[1] <= box.y1 + 40))
                code = re.search(r"Uniformat Code:\s*([A-Z]\d+)", beside)
                if not code or not OUTDOOR_CODE.match(code.group(1)):
                    continue
                key_n += 1
                stem = f"key-{key_n:02d}"
                photo = save_images(doc, [info["xref"]], folder, stem)
                rating = re.search(r"in (\w+) condition", beside)
                cost = re.search(r"Cost Estimate:\s*(\$[\d,]+)", beside)
                year = re.search(r"in (\d{4})", beside)
                rows.append({**base, "item_id": f"{report_id}_{stem}", "source_type": "key_finding", "page": pno + 1,
                             "code": code.group(1), "component": beside.split(".")[0], "description": beside,
                             "rating": rating.group(1) if rating else "", "notes": below,
                             "repair_listed": "see description", "repair_year": year.group(1) if year else "",
                             "repair_cost": cost.group(1) if cost else "", "is_roof": "no", "old_photo_count": 1,
                             "old_photos": str(pathlib.Path(photo[0]).relative_to(root)),
                             "skip_reason": "" if BUILDING_WORD[report_id] in beside
                             else "Finding is labelled for a different building"})
            continue
        if not re.search(r"(Photographic Overview|#\s?\d+\s*:)", text):
            continue
        words = page.get_text("words")
        for info in images:
            caption = caption_below(words, pymupdf.Rect(info["bbox"]))
            match = re.match(r"#?\s*(\d+)\s*[:\-]?\s*[-:]?\s*(.+)", caption)
            if not match or match.group(1) in seen:
                continue
            number, label = match.group(1), match.group(2)
            if not OUTDOOR_CAPTION.search(label) or INDOOR_CAPTION.search(label):
                continue
            seen.add(number)
            stem = f"photo-{int(number):02d}"
            photo = save_images(doc, [info["xref"]], folder, stem)
            rows.append({**base, "item_id": f"{report_id}_{stem}", "source_type": "overview_photo", "page": pno + 1,
                         "code": "", "component": label, "description": label, "rating": "", "notes": "",
                         "is_roof": "yes" if re.search("ROOF", label, re.I) else "no", "old_photo_count": 1,
                         "old_photos": str(pathlib.Path(photo[0]).relative_to(root))})
    return rows


def main(root):
    root = pathlib.Path(root).resolve()
    out = root / "data" / "items.csv"
    existing = {}
    if out.exists():
        with open(out, newline="") as f:
            existing = {r["item_id"]: r for r in csv.DictReader(f)}

    all_rows = []
    for report_id, meta in TABLE_REPORTS.items():
        with pymupdf.open(root / "data" / "reports" / report_id / "report.pdf") as doc:
            rows, total = table_rows(doc, report_id, meta, root)
        counts = [r["old_photo_count"] for r in rows]
        print(f"{report_id:20s} items={total:4d} outdoor={len(rows):3d} with_photo={sum(c > 0 for c in counts):3d} "
              f"photos={sum(counts):4d} max_per_item={max(counts, default=0)}")
        all_rows += rows
    for report_id, meta in CARD_REPORTS.items():
        with pymupdf.open(root / "data" / "reports" / report_id / "report.pdf") as doc:
            rows = card_rows(doc, report_id, meta, root)
        kinds = [r["source_type"] for r in rows]
        print(f"{report_id:20s} outdoor={len(rows):3d} key_findings={kinds.count('key_finding')} "
              f"overview={kinds.count('overview_photo')}")
        all_rows += rows

    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=MACHINE_FIELDS + HUMAN_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in all_rows:
            for field in HUMAN_FIELDS:
                row[field] = existing.get(row["item_id"], {}).get(field, "") or row.get(field, "")
            writer.writerow(row)
    print(f"wrote {len(all_rows)} rows to {out}")


if __name__ == "__main__":
    main(sys.argv[1])
