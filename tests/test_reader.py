"""The report reader's near-duplicate merge, logo and white-image rules, and the merged text reaching the verdict prompt. No models, no API."""
import io

import numpy as np
import pymupdf
import pytest
from conftest import noise, save_jpg
from PIL import Image

from rewalk import match
from rewalk.pdf import read_report
from rewalk.pipeline import run


def picture(seed):
    """A smooth random 'photo' (a tiny random image blown up): two JPEG encodings of it correlate at about 1, other seeds don't."""
    small = np.random.default_rng(seed).integers(0, 255, (6, 8, 3), dtype=np.uint8)
    return Image.fromarray(small).resize((240, 180), Image.BICUBIC)


def jpeg(im, quality):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def make_pdf(path, pages):
    """pages: a list of lists of image bytes; page i says 'Text of page i'. The PDF is dated 2020-01-15."""
    doc = pymupdf.open()
    for i, images in enumerate(pages, 1):
        page = doc.new_page()
        page.insert_text((50, 30), f"Text of page {i}")
        for k, data in enumerate(images):
            page.insert_image(pymupdf.Rect(50 + 210 * k, 50, 250 + 210 * k, 250), stream=data)
    doc.set_metadata({"creationDate": "D:20200115093000-05'00'"})
    doc.save(path)
    return path


@pytest.fixture
def twice(tmp_path):
    """Picture A on page 1 (JPEG q95) and page 3 (JPEG q60, different bytes); picture B on page 2."""
    a, b = picture(1), picture(2)
    return make_pdf(tmp_path / "twice.pdf", [[jpeg(a, 95)], [jpeg(b, 95)], [jpeg(a, 60)]]), a


def test_near_duplicates_merge_with_both_pages_and_texts(twice, tmp_path):
    r = read_report(twice[0], tmp_path / "out")
    assert [p["pages"] for p in r["photos"]] == [[1, 3], [2]]
    a = r["photos"][0]
    assert "Text of page 1" in a["text"] and "Text of page 3" in a["text"] and "Text of page 2" not in a["text"]
    assert a["text"].index("page 1") < a["text"].index("page 3")                   # page order, each page once
    assert len(a["source_sha256s"]) == 2 and a["source_sha256"] == a["source_sha256s"][0]
    assert r["merged"] == 1 and r["photos"][1]["source_sha256s"] == [r["photos"][1]["source_sha256"]]
    # the saved image is the first copy's (page 1, q95), not the later one
    with pymupdf.open(twice[0]) as doc:
        first = doc.extract_image(doc[0].get_images()[0][0])["image"]
    assert Image.open(tmp_path / "out" / a["path"]).size == Image.open(io.BytesIO(first)).size


def test_old_reader_keeps_near_duplicates_apart(twice, tmp_path):
    r = read_report(twice[0], tmp_path / "out", near_dup=False)
    assert [p["pages"] for p in r["photos"]] == [[1], [2], [3]] and r["merged"] == 0


def test_logo_rule_keeps_a_photo_on_5_pages_and_drops_a_logo_on_6(tmp_path):
    photo, logo = jpeg(picture(5), 90), jpeg(picture(6), 90)
    pdf = make_pdf(tmp_path / "logos.pdf", [[photo, logo]] * 5 + [[logo]] + [[]])  # photo on pages 1-5, logo on pages 1-6
    r = read_report(pdf, tmp_path / "new")
    assert [p["pages"] for p in r["photos"]] == [[1, 2, 3, 4, 5]] and r["logos_dropped"] == 1
    old = read_report(pdf, tmp_path / "old", near_dup=False)  # the old rule: 3 pages or more is a logo
    assert old["photos"] == [] and old["logos_dropped"] == 2


def test_mostly_white_images_are_dropped_but_not_by_the_old_reader(tmp_path):
    chart = Image.new("RGB", (300, 200), "white")
    chart.paste((0, 90, 160), (20, 20, 120, 60))   # a bar on white: a chart, table or label
    pdf = make_pdf(tmp_path / "chart.pdf", [[jpeg(chart, 95), jpeg(picture(7), 95)]])
    r = read_report(pdf, tmp_path / "new")
    assert len(r["photos"]) == 1 and r["blank_dropped"] == 1
    assert len(read_report(pdf, tmp_path / "old", near_dup=False)["photos"]) == 2


def fake(images):
    v = np.stack([np.asarray(im.convert("L").resize((8, 8)), dtype=float).ravel() for im in images])
    v -= v.mean(axis=1, keepdims=True)
    return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)


def test_the_verdict_prompt_gets_the_text_of_every_page_of_a_merged_photo(twice, tmp_path, monkeypatch):
    monkeypatch.setitem(match.CUTOFF["first"], "fake", 0.9)
    photos = tmp_path / "photos"
    photos.mkdir()
    save_jpg(twice[1], photos / "new_a.jpg", "2026:11:14 12:00:00")
    prompts = []

    def ask(prompt, images, schema):
        prompts.append(prompt)
        return {"same_item": "yes", "verdict": "same", "reason": "ok", "_usage": {"tokens_in": 1, "tokens_out": 1, "seconds": 0.1}}
    res = run(twice[0], photos, tmp_path / "run", embedder=fake, ask=ask, progress=lambda m: None)
    assert [r["report_photo"] for r in res["replaced"]] == ["p001_1"]
    assert len(prompts) == 1 and "Text of page 1" in prompts[0] and "Text of page 3" in prompts[0]
    assert "report page(s)" in prompts[0]
