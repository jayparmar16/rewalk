"""Read a PCA PDF: find the report photos, the report date, and render the pages."""
import hashlib
import re
from datetime import date
from pathlib import Path

import pymupdf
from PIL import Image

MIN_SIDE = 150      # an image needs at least this many pixels on each side to be a photo
LOGO_PAGES = 3      # an image on this many pages or more is a logo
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


def save_photo(doc, xref, smask, path):
    """Save one embedded image as an RGB JPEG. Handles soft masks and CMYK."""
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
    im.save(path, "JPEG", quality=92)


def read_report(pdf, out_dir, override_date=None):
    """Returns {date, pages, photos, logos_dropped, merged}. Writes photos and page PNGs under out_dir."""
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
                photo = found.setdefault(sha, {"xref": xref, "smask": smask, "pages": [], "source_sha256": sha})
                if pno not in photo["pages"]:
                    photo["pages"].append(pno)
        logos = [p for p in found.values() if len(p["pages"]) >= LOGO_PAGES]
        photos = sorted((p for p in found.values() if len(p["pages"]) < LOGO_PAGES), key=lambda p: p["pages"])
        per_page = {}
        for p in photos:
            first = p["pages"][0]
            per_page[first] = per_page.get(first, 0) + 1
            p["id"] = f"p{first:03d}_{per_page[first]}"
            p["path"] = f"report_photos/{p['id']}.jpg"
            save_photo(doc, p.pop("xref"), p.pop("smask"), out_dir / p["path"])
            p["text"] = "\n".join(doc[n - 1].get_text() for n in p["pages"])[:MAX_TEXT]
        pages = {}
        for n in sorted({n for p in photos for n in p["pages"]}):
            pages[n] = f"pages/p{n:03d}.png"
            doc[n - 1].get_pixmap(dpi=100).save(out_dir / pages[n])
        return {"date": when.isoformat(), "n_pages": len(doc), "photos": photos, "pages": pages,
                "logos_dropped": len(logos), "merged": len(xrefs) - len(found)}
