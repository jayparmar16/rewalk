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


def test_caption_is_the_text_just_below_else_just_above_else_empty(tmp_path):
    doc = pymupdf.open()
    rect = pymupdf.Rect(50, 300, 250, 500)
    for i, (text, y) in enumerate([("Roof membrane, Good", 520), ("Boiler room", 285), ("Far away text", 700)], 1):
        page = doc.new_page()
        page.insert_text((50, 30), "Page header far above")
        page.insert_image(rect, stream=jpeg(picture(20 + i), 90))
        page.insert_text((50, y), text)
    doc.set_metadata({"creationDate": "D:20200115093000-05'00'"})
    doc.save(tmp_path / "caps.pdf")
    r = read_report(tmp_path / "caps.pdf", tmp_path / "out")
    assert [(p["id"], p["caption"]) for p in r["photos"]] == [("p001_1", "Roof membrane, Good"), ("p002_1", "Boiler room"), ("p003_1", "")]


def test_caption_on_an_iplan_page_is_the_item_and_its_condition(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    for y, text in [(90, "Item\nDescription"), (130, "B2011 Exterior Wall Construction\nExterior Brick Wall- New Addition"),
                    (170, "Condition\nGood"), (210, "Unit Cost\n$37.86")]:
        page.insert_textbox(pymupdf.Rect(60, y, 400, y + 40), text, fontsize=10)
    page.insert_image(pymupdf.Rect(60, 260, 260, 460), stream=jpeg(picture(31), 90))
    page.insert_text((60, 480), "Unit Cost $12")  # the nearest block is not the item, so the item block must win
    doc.set_metadata({"creationDate": "D:20200115093000-05'00'"})
    doc.save(tmp_path / "iplan.pdf")
    assert read_report(tmp_path / "iplan.pdf", tmp_path / "out")["photos"][0]["caption"] == "Exterior Brick Wall- New Addition, Good"


def test_caption_changes_nothing_else_the_reader_returns(pdf_path, tmp_path):
    r = read_report(pdf_path, tmp_path / "out")
    assert all("caption" in p for p in r["photos"]) and [p["id"] for p in r["photos"]] == ["p001_1", "p002_1", "p004_1", "p005_1"]
    assert {k for p in r["photos"] for k in p} == {"pages", "source_sha256", "source_sha256s", "id", "path", "text", "caption", "places"}


def test_caption_joins_a_wrapped_iplan_description_and_allows_a_slight_overlap(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    for y, text in [(90, "Item\nDescription"), (130, "D2014 Sinks\nCommercial Grade Kitchen Sinks, multiple\ncompartments"),
                    (190, "Condition\nGood")]:
        page.insert_textbox(pymupdf.Rect(60, y, 400, y + 50), text, fontsize=10)
    page.insert_image(pymupdf.Rect(60, 260, 260, 460), stream=jpeg(picture(41), 90))
    page2 = doc.new_page()  # no item block: the caption box starts 1 point inside the photo, a page header ends just above it
    page2.insert_text((60, 255), "C11 page header")
    page2.insert_image(pymupdf.Rect(60, 260, 260, 460), stream=jpeg(picture(42), 90), keep_proportion=False)
    page2.insert_text((60, 471), "Elevator")
    doc.set_metadata({"creationDate": "D:20200115093000-05'00'"})
    doc.save(tmp_path / "wrap.pdf")
    caps = [p["caption"] for p in read_report(tmp_path / "wrap.pdf", tmp_path / "out")["photos"]]
    assert caps == ["Commercial Grade Kitchen Sinks, multiple compartments, Good", "Elevator"]
