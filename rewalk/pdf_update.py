"""Make the updated PDF: the original report with each approved new photo swapped in where the old photo was.

decisions() turns results.json + review.json into a plan (which report photo gets which new photo; what is undecided or in conflict).
make_pdf() carries the plan out by writing the new JPEG into each old image object, which keeps every position and size
(page.replace_image does the same but leaves a second copy of the JPEG in the file). The original is only read.
"""
import io
import os
import textwrap
from pathlib import Path

import pymupdf
from PIL import Image

from .photos import load_image

DPI = 150        # the new photo is cut to this resolution at its printed size (never enlarged); the report's own photos are about 100
JPEG_QUALITY = 85
LINE = 9         # points: height of the "Photo updated" line
ROTATED = "drawn rotated, mirrored or on a rotated page"


def decisions(res, reviews):
    """What the reviews say. Returns {jobs, undecided, conflicts}.
    jobs: {report photo id the new photo goes into: (replaced row, review)}.
    Approved (accepted or changed) goes to the row's own report photo; a re-pick goes to the photo the reviewer chose;
    "none" and a wrong match with no pick keep the old photo (no job). No review yet is undecided.
    conflicts: [(report photo id, [new photo names])] where two new photos want the same report photo."""
    jobs, undecided, wanted = {}, [], {}
    for row in res["replaced"]:
        rv = reviews.get(row["report_photo"])
        if rv is None:
            undecided.append(row["report_photo"])
            continue
        target = row["report_photo"] if rv["status"] in ("accepted", "changed") else rv.get("match")
        if target in (None, "none"):
            continue
        wanted.setdefault(target, []).append((row, rv))
    for target, rows in wanted.items():
        jobs[target] = rows[0]
    conflicts = [(t, [r["name"] for r, _ in rows]) for t, rows in wanted.items() if len(rows) > 1]
    return {"jobs": jobs, "undecided": undecided, "conflicts": conflicts}


def crop_jpeg(im, w_pt, h_pt):
    """Centre-crop to the printed shape, shrink to DPI at the printed size (never enlarge), JPEG bytes."""
    ratio, (w, h) = w_pt / h_pt, im.size
    if w / h > ratio:
        cw, ch = round(h * ratio), h
    else:
        cw, ch = w, round(w / ratio)
    left, top = (w - cw) // 2, (h - ch) // 2
    im = im.crop((left, top, left + cw, top + ch)).convert("RGB")
    if im.width > (tw := round(w_pt / 72 * DPI)):
        im = im.resize((tw, max(1, round(tw / ratio))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=JPEG_QUALITY)
    return buf.getvalue()


def put_jpeg(doc, xref, jpeg):
    """Make image object `xref` this JPEG (any old mask, filter and predictor go), so every place that draws it shows the new photo."""
    w, h = Image.open(io.BytesIO(jpeg)).size
    doc.update_stream(xref, jpeg, new=True, compress=False)
    for k, v in (("Width", w), ("Height", h), ("BitsPerComponent", 8), ("ColorSpace", "/DeviceRGB"), ("Filter", "/DCTDecode"),
                 ("DecodeParms", "null"), ("SMask", "null"), ("Mask", "null"), ("Decode", "null")):
        doc.xref_set_key(xref, k, str(v))


def stamp(page, rect, text):
    """A small grey line under the photo if the white space there is free, else on a light band over the photo's bottom edge."""
    size = min(7, max(4, rect.width / (len(text) * 0.52)))
    under = pymupdf.Rect(rect.x0, rect.y1 + 1, rect.x1, rect.y1 + 1 + LINE)
    busy = any(pymupdf.Rect(b[:4]).intersects(under) for b in page.get_text("blocks"))  # text and pictures
    y = under.y1 - 2
    if busy or under.y1 > page.rect.y1 - 10:
        band = pymupdf.Rect(rect.x0, rect.y1 - LINE - 1, rect.x1, rect.y1)
        page.draw_rect(band, color=None, fill=(1, 1, 1), fill_opacity=0.85)
        y = band.y1 - 2.5
    page.insert_text((rect.x0 + 2, y), text, fontsize=size, color=(0.3, 0.3, 0.3))


def latin(s):
    return str(s).encode("latin-1", "replace").decode("latin-1")  # the built-in font has Latin-1 only


def summary_pages(doc, rows, skipped):
    """The last page(s), "Updated photos": one entry per swapped photo."""
    size = doc[0].rect
    page, y = None, 0
    lines = []
    for r in rows:
        lines += [(True, r[0])] + [(False, ln) for ln in textwrap.wrap(r[1], 105)]
    if skipped:
        lines += [(True, "Notes")] + [(False, ln) for s in skipped for ln in textwrap.wrap(s, 105)]
    for head, text in lines:
        if page is None or y > size.height - 50:
            page = doc.new_page(-1, width=size.width, height=size.height)
            page.insert_text((36, 44), "Updated photos", fontsize=15)
            y = 70
        page.insert_text((36 if head else 48, y), latin(text), fontsize=9 if head else 8, fontname="hebo" if head else "helv")
        y += 11.5 if head else 10.5
    if page is None:
        doc.new_page(-1, width=size.width, height=size.height).insert_text((36, 44), "Updated photos: none", fontsize=15)


def make_pdf(src, photos_dir, res, jobs, out):
    """Write `out` from `src` with each job's new photo at every place of its report photo. Returns
    {photos, places, skipped}. `skipped` lists notes: places left as they were (with the reason) and shapes that differ. src is never changed."""
    photos = {p["id"]: p for p in res["report"]["photos"]}
    photos_dir = Path(photos_dir).resolve()
    rows, skipped, n_places = [], [], 0
    with pymupdf.open(src) as doc:
        for tid, (row, rv) in jobs.items():
            old = photos[tid]
            path = (photos_dir / row["name"]).resolve()
            if not path.is_relative_to(photos_dir):
                raise ValueError(f"Bad photo name: {row['name']}")
            new, day, done = load_image(path), (row["date"] or "")[:10], []
            by_xref = {}
            for pl in old["places"]:
                by_xref.setdefault(pl["xref"], []).append(pl)
            for xref, places in by_xref.items():
                pages = sorted({pl["page"] for pl in places})
                plain = all(doc[pl["page"] - 1].rotation == 0 for pl in places) and all(
                    m.a > 0 and m.d > 0 and abs(m.b) < 1e-3 and abs(m.c) < 1e-3
                    for pl in places for _, m in doc[pl["page"] - 1].get_image_rects(xref, transform=True))
                if not plain:
                    skipped.append(f"{tid} on page {', '.join(map(str, pages))}: {ROTATED}.")
                    continue
                r0 = pymupdf.Rect(places[0]["rect"])
                if any(abs(pymupdf.Rect(pl["rect"]).width / pymupdf.Rect(pl["rect"]).height / (r0.width / r0.height) - 1) > 0.03 for pl in places):
                    skipped.append(f"{tid}: page {', '.join(map(str, pages))} draws one picture at different shapes; it is cut to the first.")
                put_jpeg(doc, xref, crop_jpeg(new, r0.width, r0.height))
                done += places
            for pl in done:
                stamp(doc[pl["page"] - 1], pymupdf.Rect(pl["rect"]), f"Photo updated {day}")
            n_places += len(done)
            if done:
                v = row["verdict"]
                ai = "none" if not v or "error" in v else v["verdict"]
                how = "approved" if rv["status"] == "accepted" else f"approved, verdict changed to {rv['verdict']}" if rv["status"] == "changed" \
                    else f"re-picked from {row['report_photo']}"
                pgs = sorted({pl["page"] for pl in done})
                rows.append((f"{tid}  {(old.get('caption') or '')[:90]}",
                             f"page{'s' if len(pgs) > 1 else ''} {', '.join(map(str, pgs))}; old photo {res['report_date']}; new photo {day} ({row['name']}); "
                             f"AI verdict: {ai}; decision: {how}."))
        summary_pages(doc, rows, skipped)
        tmp = Path(str(out) + ".tmp")
        doc.save(tmp, garbage=3, deflate=True)
    os.replace(tmp, out)
    return {"photos": len(rows), "places": n_places, "skipped": skipped}
