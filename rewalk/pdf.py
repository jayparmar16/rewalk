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


def read_report(pdf, out_dir, override_date=None, near_dup=True):
    """Returns {date, pages, photos, logos_dropped, merged, blank_dropped}. Writes photos and page PNGs under out_dir.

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
                photo = found.setdefault(sha, {"xref": xref, "smask": smask, "pages": [], "source_sha256": sha, "source_sha256s": [sha]})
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
            load_photo(doc, p.pop("xref"), p.pop("smask")).save(out_dir / p["path"], "JPEG", quality=92)
            p["text"] = "\n".join(doc[n - 1].get_text() for n in p["pages"])[:MAX_TEXT]
        pages = {}
        for n in sorted({n for p in photos for n in p["pages"]}):
            pages[n] = f"pages/p{n:03d}.png"
            doc[n - 1].get_pixmap(dpi=100).save(out_dir / pages[n])
        return {"date": when.isoformat(), "n_pages": len(doc), "photos": photos, "pages": pages,
                "logos_dropped": len(logos), "merged": len(xrefs) - len(found) + near, "blank_dropped": blanks}
