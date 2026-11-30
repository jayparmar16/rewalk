import hashlib

import pymupdf
import pytest
from PIL import Image

from rewalk.pdf import read_report


def test_reader_rules(pdf_path, tmp_path):
    r = read_report(pdf_path, tmp_path / "out")
    by_pages = {tuple(p["pages"]): p for p in r["photos"]}
    assert sorted(by_pages) == [(1,), (2, 6), (4,), (5,)]  # icon and logo are gone, photo B is merged
    assert r["logos_dropped"] == 1 and r["merged"] == 1 and r["date"] == "2020-01-15"
    assert [p["id"] for p in r["photos"]] == ["p001_1", "p002_1", "p004_1", "p005_1"]
    assert "Item text on page 2" in by_pages[(2, 6)]["text"] and "page 6" in by_pages[(2, 6)]["text"]
    assert sorted(r["pages"]) == [1, 2, 4, 5, 6]  # a page PNG for every page that has a photo
    assert (tmp_path / "out" / r["pages"][1]).exists()

    red = Image.open(tmp_path / "out" / by_pages[(4,)]["path"]).convert("RGB").getpixel((100, 100))  # CMYK became RGB
    green = Image.open(tmp_path / "out" / by_pages[(5,)]["path"]).convert("RGB").getpixel((100, 100))  # not black
    assert red[0] > 150 and red[1] < 100 and red[2] < 100
    assert green[1] > 150 and green[0] < 80

    with pymupdf.open(pdf_path) as doc:  # source_sha256 is the sha of the raw embedded bytes
        shas = {hashlib.sha256(doc.extract_image(x[0])["image"]).hexdigest() for x in doc[0].get_images()}
    assert by_pages[(1,)]["source_sha256"] in shas


def test_report_date(pdf_path, tmp_path):
    assert read_report(pdf_path, tmp_path / "a", "2021-02-03")["date"] == "2021-02-03"
    doc = pymupdf.open(pdf_path)
    doc.set_metadata({"creationDate": "", "modDate": ""})
    doc.save(tmp_path / "nodate.pdf")
    with pytest.raises(ValueError, match="report-date"):
        read_report(tmp_path / "nodate.pdf", tmp_path / "b")


def test_zero_date_counts_as_no_date(pdf_path, tmp_path):
    doc = pymupdf.open(pdf_path)
    doc.set_metadata({"creationDate": "D:00000000000000", "modDate": "D:20190102000000"})
    doc.save(tmp_path / "zero.pdf")
    assert read_report(tmp_path / "zero.pdf", tmp_path / "a")["date"] == "2019-01-02"  # falls back to modDate
