"""Read a PCA PDF: find the report photos, the report date, and render the pages."""
import hashlib
import re
from datetime import date
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

MIN_SIDE = 150      # an image needs at least this many pixels on each side to be a photo
LOGO_PAGES = 6      # a picture on this many pages or more is a logo (data: real photos show on at most 5 pages, logos on 7 or more)
OLD_LOGO_PAGES = 3  # the same rule before near-duplicates were merged; near_dup=False keeps it (Test 1 and Test 2 use that)
BLANK = 0.6         # an image with at least this share of pure-white pixels is a chart, table, label or plan, not a photo (real photos: 0.33 at most)
NEAR_DUP = 0.99     # 32x24 grayscale correlation at or above this: the same picture (true copies >= 0.995, two different charts 0.957)
MAX_TEXT = 4000     # ponytail: page text is cut here; use a summary if pages get longer
CAPTION_GAP = 40    # points: a text block must start this close to the photo (below it, else above it) to be its caption
MAX_CAPTION = 120   # characters
SLACK = 15          # points: how far a caption box may reach into the photo's bottom edge


def report_date(doc, override=None):
    """Date from `override` (YYYY-MM-DD), else the PDF's creationDate, then modDate."""
    if override:
        return date.fromisoformat(str(override))
    for key in ("creationDate", "modDate"):
        m = re.match(r"D:(\d{4})(\d\d)(\d\d)", doc.metadata.get(key) or "")
        try:
            if m:
                return date(*map(int, m.groups()))
        except ValueError:  # e.g. D:00000000, which some tools write; treat as no date
            pass
    raise ValueError("The PDF has no creation or modification date. Pass the report date (--report-date YYYY-MM-DD).")


def load_photo(doc, xref, smask):
    """One embedded image as an RGB PIL image. Handles soft masks and CMYK."""
    pix = pymupdf.Pixmap(doc, xref)
    if pix.alpha:
        pix = pymupdf.Pixmap(pix, 0)  # drop it; the soft mask below is what counts
    if pix.colorspace is None or pix.colorspace.n != 3:  # gray, CMYK, ...
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    if smask:
        pix = pymupdf.Pixmap(pix, pymupdf.Pixmap(doc, smask))  # adds the mask as an alpha channel
    im = Image.frombytes("RGBA" if pix.alpha else "RGB", (pix.width, pix.height), pix.samples)
    if pix.alpha:  # ponytail: transparent areas become white; a black background may suit some PDFs better
        flat = Image.new("RGB", im.size, "white")
        flat.paste(im, mask=im.getchannel("A"))
        im = flat
    return im


def thumb(im):
    """32x24 grayscale, centred and normalised: two copies of one picture have a dot product near 1."""
    v = np.asarray(im.convert("L").resize((32, 24)), dtype=float).ravel()
    v = v - v.mean()
    return v / (np.linalg.norm(v) + 1e-9)


def item_name(page):
    """iPlan item pages (Meridian, JH Johnson): an "Item / Description" label block, then the item block
    ("B2011 Exterior Wall Construction" / "Exterior Brick Wall- New Addition"), then "Condition / Good". Returns "Exterior Brick Wall- New Addition, Good"."""
    blocks = sorted((b for b in page.get_text("blocks") if b[6] == 0), key=lambda b: (b[1], b[0]))
    texts = [[ln.strip() for ln in b[4].splitlines() if ln.strip()] for b in blocks]
    for i, t in enumerate(texts[:-1]):
        if t == ["Item", "Description"] and texts[i + 1]:
            cond = next((u[1] for u in texts[i + 2:i + 4] if len(u) == 2 and u[0] == "Condition"), "")
            desc = " ".join(texts[i + 1][1:] or texts[i + 1]).rstrip(", ")  # line 1 is the item code; a long description wraps onto more lines
            return ", ".join(x for x in (desc, cond) if x)
    return ""


def caption(page, xref):
    """What the report says about a photo: the item name on an iPlan page, else the text block nearest the image
    (just below it, else just above it, within CAPTION_GAP). "" if none. ponytail: two layouts known; add rules per layout as they show up."""
    if name := item_name(page):
        return name[:MAX_CAPTION]
    rects = page.get_image_rects(xref)
    if not rects:
        return ""
    r = rects[0]
    # blocks are (x0, y0, x1, y1, text, block_no, type); type 0 is text; the block must overlap the image sideways
    near = [b for b in page.get_text("blocks") if b[6] == 0 and b[4].strip() and b[0] < r.x1 and b[2] > r.x0]
    below = [b for b in near if -SLACK <= b[1] - r.y1 <= CAPTION_GAP]  # SLACK: a caption box often overlaps the photo's edge a little
    above = [b for b in near if 0 <= r.y0 - b[3] <= CAPTION_GAP]
    best = min(below, key=lambda b: abs(b[1] - r.y1)) if below else min(above, key=lambda b: r.y0 - b[3]) if above else None
    return " ".join(best[4].split())[:MAX_CAPTION] if best else ""


def read_report(pdf, out_dir, override_date=None, near_dup=True):
    """Returns {date, pages, page_sizes, photos, logos_dropped, merged, blank_dropped}. Writes photos and page PNGs under out_dir.
    Each photo has `places`: one {page, xref, rect: [x0, y0, x1, y1] in PDF points} for every place a copy of it is drawn
    (merged near-duplicates included), so the photo can be outlined on its page or swapped in the PDF (pdf_update.py).
    `page_sizes` is {page: [width, height]} in points for every page in `pages`.

    Byte-identical images always merge. near_dup=True also merges images whose thumbnails correlate at NEAR_DUP or more
    (the PDF recompresses each picture, and the report shows it twice), drops logos on LOGO_PAGES or more pages
    and drops mostly-white images (BLANK: charts, tables, number labels, plans).
    near_dup=False is the old reader (exact merge only, logos on 3 or more pages, no white filter), kept so Test 1 and Test 2 stay reproducible.
    A merged photo keeps the union of its pages and the text of all of them; its image and `source_sha256` are the first
    (lowest page) copy's, and `source_sha256s` lists every copy.
    """
    out_dir = Path(out_dir)
    (out_dir / "report_photos").mkdir(parents=True, exist_ok=True)
    (out_dir / "pages").mkdir(exist_ok=True)
    with pymupdf.open(pdf) as doc:
        when = report_date(doc, override_date)
        found = {}  # sha256 of the raw image bytes -> photo; identical images merge here
        xrefs = set()
        for pno, page in enumerate(doc, 1):
            for xref, smask, w, h, bpc, *_ in page.get_images(full=True):
                if w < MIN_SIDE or h < MIN_SIDE or bpc == 1:  # ponytail: 1-bit images (stencil masks, scans) are skipped as non-photos
                    continue
                raw = doc.extract_image(xref)["image"]
                sha = hashlib.sha256(raw).hexdigest()
                xrefs.add(xref)
                photo = found.setdefault(sha, {"xref": xref, "smask": smask, "pages": [], "source_sha256": sha, "source_sha256s": [sha], "copies": set()})
                photo["copies"].add((pno, xref))
                if pno not in photo["pages"]:
                    photo["pages"].append(pno)
        pictures = sorted(found.values(), key=lambda p: p["pages"])  # first copies come first
        blanks = near = 0
        if near_dup:  # ponytail: each picture joins the first earlier one it matches (no chaining); O(n^2) on thumbnails
            reps, thumbs = [], []
            for p in pictures:
                im = load_photo(doc, p["xref"], p["smask"])
                if (np.asarray(im).min(axis=2) >= 250).mean() >= BLANK:
                    blanks += 1
                    continue
                t = thumb(im)
                sims = np.stack(thumbs) @ t if thumbs else []
                if len(sims) and sims.max() >= NEAR_DUP:
                    rep = reps[int(sims.argmax())]
                    rep["pages"] = sorted(set(rep["pages"]) | set(p["pages"]))
                    rep["source_sha256s"].append(p["source_sha256"])
                    rep["copies"] |= p["copies"]
                    near += 1
                else:
                    reps.append(p)
                    thumbs.append(t)
            pictures = reps
        min_pages = LOGO_PAGES if near_dup else OLD_LOGO_PAGES
        logos = [p for p in pictures if len(p["pages"]) >= min_pages]
        photos = sorted((p for p in pictures if len(p["pages"]) < min_pages), key=lambda p: p["pages"])
        per_page = {}
        for p in photos:
            first = p["pages"][0]
            per_page[first] = per_page.get(first, 0) + 1
            p["id"] = f"p{first:03d}_{per_page[first]}"
            p["path"] = f"report_photos/{p['id']}.jpg"
            p["caption"] = caption(doc[first - 1], p["xref"])
            load_photo(doc, p.pop("xref"), p.pop("smask")).save(out_dir / p["path"], "JPEG", quality=92)
            p["places"] = [{"page": n, "xref": x, "rect": [round(v, 2) for v in r]}
                           for n, x in sorted(p.pop("copies")) for r in doc[n - 1].get_image_rects(x)]
            p["text"] = "\n".join(doc[n - 1].get_text() for n in p["pages"])[:MAX_TEXT]
        pages, sizes = {}, {}
        for n in sorted({n for p in photos for n in p["pages"]}):
            pages[n] = f"pages/p{n:03d}.png"
            doc[n - 1].get_pixmap(dpi=100).save(out_dir / pages[n])
            sizes[n] = [round(doc[n - 1].rect.width, 2), round(doc[n - 1].rect.height, 2)]
        return {"date": when.isoformat(), "n_pages": len(doc), "photos": photos, "pages": pages, "page_sizes": sizes,
                "logos_dropped": len(logos), "merged": len(xrefs) - len(found) + near, "blank_dropped": blanks}
