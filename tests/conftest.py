import io

import numpy as np
import pymupdf
import pytest
from PIL import ExifTags, Image


def noise(seed, size=(200, 200)):
    """A random-noise picture: each seed is a different 'photo'."""
    return Image.fromarray(np.random.default_rng(seed).integers(0, 255, (*size[::-1], 3), dtype=np.uint8))


def png(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def save_jpg(im, path, taken=None):
    exif = Image.Exif()
    if taken:
        exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.DateTimeOriginal] = taken
    im.save(path, "JPEG", quality=95, exif=exif)


@pytest.fixture
def pdf_path(tmp_path):
    """A 6-page PDF dated 2020-01-15 with: a photo, a small icon, a logo on 3 pages, the same photo on 2 pages (two xrefs),
    a CMYK image (pure red) and an image with a soft mask (opaque green)."""
    doc = pymupdf.open()
    box = pymupdf.Rect(50, 50, 250, 250)
    for i in range(1, 6):
        doc.new_page().insert_text((50, 30), f"Item text on page {i}")
    doc[0].insert_image(box, stream=png(noise(1)))                                   # photo A
    doc[0].insert_image(pymupdf.Rect(300, 50, 360, 110), stream=png(noise(2, (60, 60))))  # icon: too small
    for page in list(doc)[:3]:
        page.insert_image(pymupdf.Rect(300, 300, 500, 500), stream=png(noise(3)))      # logo: 3 pages
    doc[1].insert_image(box, stream=png(noise(4)))                                   # photo B on pages 2 and 6
    other = pymupdf.open()  # page 6 comes from another PDF, so its copy of photo B has a different xref
    other.new_page().insert_text((50, 30), "Item text on page 6")
    other[0].insert_image(box, stream=png(noise(4)))
    doc.insert_pdf(other)
    cmyk = pymupdf.Pixmap(pymupdf.csCMYK, pymupdf.IRect(0, 0, 200, 200), False)
    cmyk.set_rect(cmyk.irect, (0, 255, 255, 0))
    doc[3].insert_image(box, pixmap=cmyk)
    rgba = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 200), True)
    rgba.set_rect(rgba.irect, (0, 200, 0, 255))
    doc[4].insert_image(box, pixmap=rgba)
    doc.set_metadata({"creationDate": "D:20200115093000-05'00'"})
    path = tmp_path / "report.pdf"
    doc.save(path)
    return path
