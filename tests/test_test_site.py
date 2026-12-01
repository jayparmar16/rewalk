"""The test-results site (scripts/test_site.py): the markdown tables, the CSV-to-rows parsing for one test, Test 1e picked up only when its
results exist, thumbnails, and that the site never points outside runs/test_site. Fake data in a temp folder only."""
import csv
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pytest  # noqa: E402
from PIL import Image  # noqa: E402

import test_site as ts  # noqa: E402


@pytest.fixture(autouse=True)
def restore_globals():
    old = ts.ROOT, ts.OUT
    yield
    ts.ROOT, ts.OUT = old


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def t1_row(level, photo, **kw):
    row = {"level": level, "photo": photo, "item_id": "meridian_2018_B1", "expected_verdict": "worse", "report_photo": "data/old_photos/meridian_2018/B1_1.jpeg",
           "also_matches": "", "acceptable_ids": "p001_1;p002_1", "best_embedder": "megaloc", "first_pick": "p001_1", "first_right": "True",
           "lightglue_pick": "p003_1", "lightglue_count": "30", "lightglue_right": "False", "vlm_pick": "none", "vlm_right": "False"}
    for e, s in (("clip", 0.8), ("dinov2", 0.5), ("megaloc", 0.4)):
        row.update({f"{e}_top1": "p001_1", f"{e}_score": s, f"{e}_top5": "p001_1;p003_1;p004_1;p005_1;p006_1", f"{e}_top1_ok": "True", f"{e}_top5_ok": "True", f"{e}_right_with_cutoff": "True"})
    row.update(kw)
    return row


def fake_repo(tmp_path, with_1e=False):
    (tmp_path / "plan.md").write_text("# Plan\n\n### Test 1 rules (fixed before running)\n\n- Rule one.\n- **Rule two** with `code`.\n\n### Next\n\nx\n", encoding="utf-8")
    write_csv(tmp_path / "results" / "test1" / "per_photo.csv", [t1_row("aligned", "set_2/a.jpg"), t1_row("mild", "set_2/b.jpg", first_right="False", first_pick="p003_1"), t1_row("hard", "set_3/c.jpg")])
    (tmp_path / "results" / "test1" / "summary.md").write_text("# Test 1 results\n\n## Cutoffs\n\n| embedder | cutoff |\n|---|---|\n| clip | 0.7 |\n| dinov2 | 0.6 |\n| megaloc | 0.2 |\n", encoding="utf-8")
    if with_1e:
        d = tmp_path / "results" / "test1e"
        d.mkdir(parents=True)
        (d / "summary.md").write_text("# Test 1e results\n\n| model | right |\n|---|---|\n| qwen | 7/10 |\n", encoding="utf-8")
        write_csv(d / "picker_step1.csv", [{"photo": "mild/set_2/b.jpg", "candidates": "p001_1;p003_1;p004_1;p005_1;p006_1", "qwen3.5-4b_T_letter": "A", "qwen3.5-4b_T_choice": "1",
                                            "qwen3.5-4b_T_right": "True", "qwen3.5-4b_T_invalid": "False", "qwen3.5-4b_T_seconds": "60", "qwen3.5-4b_T_tokens_out": "7000",
                                            "qwen3.5-4b_T_thinking_chars": "30000", "qwen3.5-4b_T_context_full": "0"}])


class Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.refs += [(tag, a[k]) for k in ("src", "href") if a.get(k)]


def refs_of(site):
    out = []
    for f in site.glob("*.html"):
        p = Refs()
        p.feed(f.read_text(encoding="utf-8"))
        out += [(f.name, t, v) for t, v in p.refs]
    return out


def test_markdown_table_list_and_escaping():
    html = ts.md("# Title\n\n| a | b |\n|---|---|\n| 1 | `x<y` |\n| **2** | <script>alert(1)</script> |\n\n- one\n  - nested\n- two\n")
    assert "<h1>Title</h1>" in html
    assert html.count("<th>") == 2 and "<th>a</th><th>b</th>" in html
    assert "<td>1</td><td><code>x&lt;y</code></td>" in html
    assert "<td><strong>2</strong></td>" in html
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "<ul><li>one<ul><li>nested</li></ul></li><li>two</li></ul>" in html
    assert "<a " not in ts.md("[x](javascript:alert(1))") and '<a href="https://e.com"' in ts.md("[x](https://e.com)")  # only http(s) links become links


def test_parse_tables_and_section():
    text = "## A\n\n| h1 | h2 |\n|---|---|\n| 1 | 2 |\n\n### B x\n\nbody\n\n### C\n\nz"
    t = ts.parse_tables(text)
    assert t == [{"title": "A", "header": ["h1", "h2"], "rows": [["1", "2"]]}]
    assert ts.section(text, "B ") == "body"
    assert ts.section(text, "missing") == ""
    assert ts.interval("80.2 to 97.1") == (80.2, 97.1) and ts.interval("-") == (None, None)


def test_bars_has_bars_reference_lines_and_intervals():
    svg = ts.bars("t", [{"label": "a", "value": 50, "lo": 40, "hi": 60}, {"group": "g"}, {"label": "b", "value": 100, "cls": "s2"}], refs=[(90, "need 90")])
    assert svg.count("<rect") == 2 and "need 90" in svg and 'class="ci"' in svg and "viewBox" in svg


def test_test1_csv_becomes_rows_chips_and_filters(tmp_path):
    fake_repo(tmp_path)
    ts.build(tmp_path)
    page = (tmp_path / "runs" / "test_site" / "test1.html").read_text(encoding="utf-8")
    assert page.count('<tr class="row"') == 3
    assert 'data-level="mild"' in page and 'data-edit="worse"' in page
    # the right candidates (p001_1 is in acceptable_ids) are marked, and the pickers' answers are chips under them
    assert 'class="cand right"' in page and ">1st<" in page and ">LG<" in page
    assert "data-res" in page and "&quot;first&quot;: 0" in page  # the mild photo's first choice was wrong
    assert "Rule one." in page and "<strong>Rule two</strong>" in page  # the rules come from plan.md
    assert "test1.html" in (tmp_path / "runs" / "test_site" / "index.html").read_text(encoding="utf-8")


def test_site_never_points_outside_and_writes_only_its_folder(tmp_path):
    fake_repo(tmp_path, with_1e=True)
    before = {p for p in tmp_path.rglob("*")}
    ts.build(tmp_path)
    site = tmp_path / "runs" / "test_site"
    new = {p for p in tmp_path.rglob("*")} - before
    assert new and all(site in p.parents or p in (tmp_path / "runs", site) for p in new)
    for page, tag, v in refs_of(site):
        assert not re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", v) or v.startswith(("http://", "https://")) and tag == "a", (page, v)  # no file:, no data:
        assert not v.startswith(("/", "\\")) and ".." not in v and not re.match(r"[a-zA-Z]:", v), (page, v)
        if tag == "img" or (tag == "a" and not v.startswith(("#", "http"))):
            assert (site / v.split("#")[0]).exists(), (page, v)
    html = "".join(f.read_text(encoding="utf-8") for f in site.glob("*.html"))
    assert "<script src" not in html and "@import" not in html and "url(http" not in html


def test_test1e_only_when_results_exist(tmp_path):
    fake_repo(tmp_path)
    ts.build(tmp_path)
    site = tmp_path / "runs" / "test_site"
    assert not (site / "test1e.html").exists() and "test1e.html" not in (site / "index.html").read_text(encoding="utf-8")
    (tmp_path / "results" / "test1e").mkdir()
    (tmp_path / "results" / "test1e" / "summary.md").write_text("# Test 1e results\n\nsoon\n", encoding="utf-8")
    write_csv(tmp_path / "results" / "test1e" / "picker_step1.csv", [{"photo": "mild/set_2/b.jpg", "candidates": "p001_1;p003_1;p004_1;p005_1;p006_1", "qwen3.5-4b_T_letter": "A",
                                                                       "qwen3.5-4b_T_choice": "1", "qwen3.5-4b_T_right": "True", "qwen3.5-4b_T_seconds": "60",
                                                                       "qwen3.5-4b_T_tokens_out": "7000", "qwen3.5-4b_T_thinking_chars": "30000", "qwen3.5-4b_T_context_full": "0"}])
    ts.build(tmp_path)
    page = (site / "test1e.html").read_text(encoding="utf-8")
    assert "test1e.html" in (site / "index.html").read_text(encoding="utf-8")
    assert "Qwen3.5 4B, T" in page and "30000 thinking chars" in page and page.count('<tr class="row"') == 1
    import shutil
    shutil.rmtree(tmp_path / "results" / "test1e")  # results gone: the page of the earlier run is removed too
    ts.build(tmp_path)
    assert not (site / "test1e.html").exists()


def test_test1e_step2_and_verdict_files_are_read(tmp_path):
    fake_repo(tmp_path, with_1e=True)
    d = tmp_path / "results" / "test1e"
    cols = {f"qwen3.5-4b_TE_{c}": v for c, v in (("same_item", "yes"), ("verdict", "same"), ("right", "False"), ("failed", "False"), ("seconds", "80"),
                                               ("tokens_out", "9000"), ("thinking_chars", "40000"), ("context_full", "0"))}
    write_csv(d / "verdict_step1.csv", [{"photo": "hard/set_3/e40f8602.jpg", "expected": "repaired", "luna_run1": "repaired", **cols}])
    write_csv(d / "per_photo.csv", [{"level": "mild", "photo": "set_2/b.jpg", "item_id": "x", "report_photo": "r", "candidates": "p001_1;p003_1;p004_1;p005_1;p006_1", "first_right_1b": "True",
                                     "luna_pick_1b": "p001_1", "luna_right_1b": "True", "qwen3.5-4b_T_choice": "2", "qwen3.5-4b_T_pick": "p003_1", "qwen3.5-4b_T_right": "False"}])
    ts.build(tmp_path)
    page = (tmp_path / "runs" / "test_site" / "test1e.html").read_text(encoding="utf-8")
    assert "could not be read" not in page
    assert page.count('<tr class="row"') == 3  # 1 picker step 1, 1 step 2, 1 verdict
    assert "Qwen3.5 4B, TE" in page and "Luna (Test 2, run 1)" in page and "B → p003_1" in page


def test_thumbnails_are_small_and_a_rerun_is_the_same(tmp_path):
    fake_repo(tmp_path)
    folder = tmp_path / "data" / "test_set" / "set_2"
    folder.mkdir(parents=True)
    Image.new("RGB", (1600, 1200), "red").save(folder / "a.jpg")
    ts.build(tmp_path)
    site = tmp_path / "runs" / "test_site"
    imgs = sorted(p.name for p in (site / "img").iterdir())
    small = [p for p in imgs if p.endswith("_s.jpg")]
    large = [p for p in imgs if p.endswith("_l.jpg")]
    assert len(small) == 1 and len(large) == 1
    assert max(Image.open(site / "img" / small[0]).size) == ts.SMALL and max(Image.open(site / "img" / large[0]).size) == ts.LARGE
    first = {f.name: f.read_bytes() for f in site.glob("*.html")}
    (site / "img" / "orphan_s.jpg").write_bytes(b"x")
    ts.build(tmp_path)
    assert {f.name: f.read_bytes() for f in site.glob("*.html")} == first  # same inputs, same pages
    assert sorted(p.name for p in (site / "img").iterdir()) == imgs  # the unused file was deleted, the others kept


def test_build_refuses_to_write_elsewhere(tmp_path):
    ts.ROOT, ts.OUT = tmp_path, tmp_path / "somewhere_else"
    with pytest.raises(AssertionError):
        ts.build()


def test_test1f_only_when_results_exist_and_lists_the_negatives(tmp_path):
    fake_repo(tmp_path)
    ts.build(tmp_path)
    site = tmp_path / "runs" / "test_site"
    assert not (site / "test1f.html").exists() and "test1f.html" not in (site / "index.html").read_text(encoding="utf-8")
    d = tmp_path / "results" / "test1f"
    d.mkdir(parents=True)
    (d / "summary.md").write_text(
        "# Test 1f results\n\n## Three cutoffs, Meridian + distractors (decides)\n\n"
        "| cutoff | right on 108 mild+hard (95% interval) | right on all 162 | decoys matched (of 6) | new negatives matched (of 40) |\n|---|---|---|---|---|\n"
        "| 0.1889 (the app now) | 105/108 (97.2%); 91.2 to 100.0 | 158/162 (97.5%) | 1 of 6 | 3 of 40 |\n"
        "| 0.2801 (Test 1b) | 97/108 (89.8%); 80.2 to 97.1 | 150/162 (92.6%) | 0 of 6 | 0 of 40 |\n"
        "| 0.2011 (new, distractor gallery) | 104/108 (96.3%); 89.5 to 100.0 | 158/162 (97.5%) | 0 of 6 | 1 of 40 |\n"
        "| Luna (Test 1b, gpt-6-luna) | 102/108 (94.4%); 89.2 to 98.3 | 153/162 (94.4%) | 4 of 6 | - |\n\n"
        "## The app's cutoff (decides)\n\n| cutoff | right on 162 | new negatives right (of 40) | total (of 202) |\n|---|---|---|---|\n"
        "| 0.1889 (the app now) | 158 | 37 | 195 |\n| 0.2011 (new, distractor gallery) | 158 | 39 | 197 |\n", encoding="utf-8")
    base = {"own_report": "mpd4d_2014", "own_report_photos_left_out": "120", "dist_top1": "barrett_2021/p007_3", "t1b_dist_top1": "", "t1b_dist_score": ""}
    write_csv(d / "negatives.csv", [{"set": "cal", "photo": "data/old_photos/mpd4d_2014/a.jpeg", "dist_score": "0.2664", "dist_matched_app": "True", "dist_matched_t1b": "False", "dist_matched_new": "True", **base},
                                    {"set": "new", "photo": "data/old_photos/mpd4d_2014/b.jpeg", "dist_score": "0.1000", "dist_matched_app": "False", "dist_matched_t1b": "False", "dist_matched_new": "False", **base}])
    ts.build(tmp_path)
    page = (site / "test1f.html").read_text(encoding="utf-8")
    assert "test1f.html" in (site / "index.html").read_text(encoding="utf-8")
    assert page.count('<tr class="row"') == 2 and "0.2011: matched" in page and "0.2011: rejected" in page  # the cal negative is matched at 0.2011, the new one is not
    assert "&quot;new&quot;: 0" in page and "&quot;new&quot;: 1" in page  # data-res: right = rejected
    assert "Cutoff 0.2011 wins 197 to 195" in (site / "index.html").read_text(encoding="utf-8") and "Luna (Test 1b)" in page
