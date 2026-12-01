"""Severity photo set (scripts/make_severity_edits.py): prompts, defect lists, answer key, and no network without --go."""
import csv
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import make_severity_edits as sev  # noqa: E402

ITEM = "Roof, Modified Bitumen"
TAIL = ("Change nothing else. Keep the camera position, framing, light and everything not mentioned exactly as they are. "
        "It must look like an ordinary, realistic phone photo. Remove the small date text in the bottom-right corner. "
        "Do not add people, readable text or license plates.")


def test_minor_prompt_is_the_plan_template():
    assert sev.prompt_for("minor", ITEM, "B3011-02") == (
        f"Add one small, early sign of wear to the {ITEM}: {sev.MINOR['B3011-02']}. Keep it small: it should cover only "
        f"a small part of the photo and be noticed only when you look closely, not at a glance. {TAIL}")


def test_moderate_prompt_is_the_plan_template():
    assert sev.prompt_for("moderate", ITEM, "B3011-02") == (
        f"Add some clear damage to the {ITEM}: {sev.MODERATE['B3011-02']}. It should be clearly visible, but limited to "
        f"part of the {ITEM}; not heavy or widespread damage. {TAIL}")


def test_all_26_items_have_both_defects():
    plan = sev.build_plan(sev.ROOT)
    codes = {p["item_id"].split("_", 2)[2] for p in plan}
    assert len(codes) == 26 and codes == set(sev.MINOR) == set(sev.MODERATE)
    assert all(sev.MINOR[c].strip() and sev.MODERATE[c].strip() and sev.MINOR[c] != sev.MODERATE[c] for c in codes)
    assert len(plan) == 52 and len({p["prompt"] for p in plan}) == 52


def test_only_picks_n_per_step():
    plan = sev.build_plan(sev.ROOT, only=5)
    assert [sum(p["severity"] == s for p in plan) for s in ("minor", "moderate")] == [5, 5]
    assert {p["source"] for p in plan if p["severity"] == "minor"} == {p["source"] for p in plan if p["severity"] == "moderate"}


def test_dry_run_answer_key_and_no_network(tmp_path):
    with mock.patch.object(sev, "OpenAI") as openai_cls:
        sev.main(["--out", str(tmp_path)])
        sev.main(["--dry-run", "--only", "2", "--out", str(tmp_path / "two")])
    openai_cls.assert_not_called()
    rows = list(csv.DictReader(open(tmp_path / "answer_key.csv", encoding="utf-8")))
    v2 = {r["source"]: r for r in csv.DictReader(open(sev.ROOT / "data/test_set/answer_key.csv", encoding="utf-8")) if r["edit"] == "same"}
    assert len(rows) == 52 and {r["severity"] for r in rows} == {"minor", "moderate"}
    assert {r["expected_verdict"] for r in rows} == {"worse"}
    for r in rows:
        assert r["report_photo"] == v2[r["source"]]["report_photo"] and r["also_matches"] == v2[r["source"]]["also_matches"]
        assert r["photo"].startswith(f"{r['severity']}/set_1/") and (tmp_path / r["photo"]).exists()
        assert r["prompt"] == sev.prompt_for(r["severity"], r["prompt"].split(" to the ", 1)[1].split(": ", 1)[0], r["item_id"].split("_", 2)[2])
    assert {"severity", "input_tokens", "output_tokens"} <= set(rows[0])
    before = (tmp_path / "answer_key.csv").read_text(encoding="utf-8")
    sev.main(["--out", str(tmp_path)])  # rerun: everything is skipped
    assert (tmp_path / "answer_key.csv").read_text(encoding="utf-8") == before


def test_go_calls_api_once_per_photo_and_records_tokens(tmp_path):
    from PIL import Image
    client = mock.MagicMock()
    buf = __import__("io").BytesIO()
    Image.new("RGB", (60, 40), "gray").save(buf, "PNG")
    client.images.edit.return_value = mock.Mock(
        data=[mock.Mock(b64_json=__import__("base64").b64encode(buf.getvalue()).decode())],
        usage=mock.Mock(input_tokens=440, output_tokens=1940))
    sev.run(sev.ROOT, tmp_path, client, "gpt-image-1.5", only=1)
    assert client.images.edit.call_count == 2
    kwargs = client.images.edit.call_args.kwargs
    assert (kwargs["size"], kwargs["quality"], kwargs["input_fidelity"]) == ("1536x1024", "medium", "high")
    rows = list(csv.DictReader(open(tmp_path / "answer_key.csv", encoding="utf-8")))
    assert [(r["input_tokens"], r["output_tokens"]) for r in rows] == [("440", "1940")] * 2


def test_go_and_dry_run_conflict_and_dry_run_cannot_write_into_data():
    with pytest.raises(SystemExit):
        sev.main(["--go", "--dry-run"])
    with mock.patch.object(sev, "OpenAI") as openai_cls, pytest.raises(AssertionError):
        sev.main(["--out", str(sev.ROOT / "data/x_test_severity")])
    openai_cls.assert_not_called()


# ---- Dallas set: prompts.csv in, <category>/<hex>.jpg and answer_key.csv out ----
CATS = ["same", "minor", "moderate", "severe", "repaired"]
DALLAS_IDS = ["p018_1", "p019_1", "p020_1"]
PROMPT_COLS = "id source category item deficiency_short wording size blur_boxes date_stamp prompt".split()


def fake_prompts(path, ids=DALLAS_IDS):
    import json
    from PIL import Image
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(PROMPT_COLS)
        for i in ids:
            src = f"data/old_photos/dallas_2026/{i}.jpeg"
            size = "1024x1536" if (lambda im: im.height > im.width)(Image.open(sev.ROOT / src)) else "1536x1024"
            for c in CATS:
                w.writerow([i, src, c, "the wall", f"crack {i}", f"{c} wording {i}", size, json.dumps([[5, 5, 40, 40]]), "no",
                            f"Verbatim prompt, {c}, {i}. Keep it."])
    return path


def test_dallas_plan_parses_and_only_takes_first_n_ids(tmp_path):
    prompts = fake_prompts(tmp_path / "prompts.csv")
    plan = sev.build_dallas_plan(sev.ROOT, prompts)
    assert len(plan) == 15 and plan[0]["key"] == ("p018_1", "same") and plan[0]["blur"] == [(5, 5, 40, 40)]
    assert plan[0]["prompt"] == "Verbatim prompt, same, p018_1. Keep it."
    two = sev.build_dallas_plan(sev.ROOT, prompts, only=2)
    assert len(two) == 10 and [p["key"][0] for p in two[::5]] == ["p018_1", "p019_1"]
    assert [p["key"][1] for p in two[:5]] == CATS


def test_dallas_dry_run_folders_answer_key_and_no_client(tmp_path):
    prompts = fake_prompts(tmp_path / "prompts.csv")
    out = tmp_path / "out"
    with mock.patch.object(sev, "OpenAI") as openai_cls:
        sev.main(["--prompts", str(prompts), "--out", str(out)])
    openai_cls.assert_not_called()
    rows = list(csv.DictReader(open(out / "answer_key.csv", encoding="utf-8")))
    assert list(rows[0]) == sev.DALLAS_FIELDS and len(rows) == 15
    verdict = {"same": "same", "minor": "worse", "moderate": "worse", "severe": "worse", "repaired": "repaired"}
    for r in rows:
        assert r["photo"].startswith(r["category"] + "/") and r["set"] == r["category"] and (out / r["photo"]).exists()
        assert r["expected_verdict"] == verdict[r["category"]] and r["model"] == "dry-run"
        assert r["severity"] == (r["category"] if r["category"] in ("minor", "moderate", "severe") else "")
        assert r["item_id"] == "dallas_2026_" + r["report_photo"] and r["deficiency_short"] == f"crack {r['report_photo']}"
    assert {r["category"] for r in rows} == set(CATS)
    before = (out / "answer_key.csv").read_text(encoding="utf-8")
    sev.main(["--prompts", str(prompts), "--out", str(out)])  # rerun: nothing new
    assert (out / "answer_key.csv").read_text(encoding="utf-8") == before


def test_dallas_default_dry_run_goes_to_temp_not_data(tmp_path):
    prompts = fake_prompts(tmp_path / "prompts.csv")
    with mock.patch.object(sev, "OpenAI") as openai_cls, pytest.raises(AssertionError):
        sev.main(["--prompts", str(prompts), "--out", str(sev.ROOT / "data/test_set_dallas")])
    openai_cls.assert_not_called()
    with pytest.raises(SystemExit):
        sev.main(["--set", "dallas", "--go", "--dry-run"])


def test_dallas_go_sends_prompt_verbatim_with_row_size_and_blurs(tmp_path):
    import base64
    import io
    from PIL import Image, ImageChops
    prompts = fake_prompts(tmp_path / "prompts.csv", ["p018_1", "p019_1"])
    sizes = {r["id"]: r["size"] for r in csv.DictReader(open(prompts, encoding="utf-8"))}
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), "gray").save(buf, "PNG")
    client = mock.MagicMock()
    client.images.edit.return_value = mock.Mock(data=[mock.Mock(b64_json=base64.b64encode(buf.getvalue()).decode())],
                                                usage=mock.Mock(input_tokens=7, output_tokens=9))
    sev.run(sev.ROOT, tmp_path / "out", client, "gpt-image-1.5", only=1, prompts=prompts)
    calls = client.images.edit.call_args_list
    assert len(calls) == 5  # one id x 5 categories
    assert {c.kwargs["prompt"] for c in calls} == {f"Verbatim prompt, {c}, p018_1. Keep it." for c in CATS}
    assert {(c.kwargs["size"], c.kwargs["quality"], c.kwargs["input_fidelity"]) for c in calls} == {(sizes["p018_1"], "medium", "high")}
    sent = Image.open(io.BytesIO(calls[0].kwargs["image"][1])).convert("RGB")
    orig = Image.open(sev.ROOT / "data/old_photos/dallas_2026/p018_1.jpeg").convert("RGB")
    assert ImageChops.difference(sent.crop((5, 5, 40, 40)), orig.crop((5, 5, 40, 40))).getbbox()  # the box was blurred
    assert not ImageChops.difference(sent.crop((60, 60, 90, 90)), orig.crop((60, 60, 90, 90))).getbbox()  # the rest was not
    rows = list(csv.DictReader(open(tmp_path / "out/answer_key.csv", encoding="utf-8")))
    assert len(rows) == 5 and {(r["input_tokens"], r["output_tokens"]) for r in rows} == {("7", "9")}
    assert all(r["model"] == "azure:gpt-image-1.5" for r in rows)


def test_dallas_viewer_links_resolve_and_unmade_photos_are_empty(tmp_path):
    import json
    import re
    import severity_viewer as viewer
    prompts = fake_prompts(tmp_path / "prompts.csv", ["p018_1", "p019_1"])
    out = tmp_path / "out"
    sev.main(["--prompts", str(prompts), "--out", str(out), "--only", "1"])  # only p018_1 is made
    viewer.main(out, prompts)
    html = (out / "index.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r"const DATA = (.*?), MARK = ", html, re.S).group(1))
    assert [g["item_id"] for g in data] == ["p018_1", "p019_1"] and list(data[0]["cells"]) == CATS
    assert all((out / g["report"]).exists() for g in data)
    assert all((out / c["photo"]).exists() for c in data[0]["cells"].values())
    assert all(c["photo"] is None for c in data[1]["cells"].values())
    assert data[0]["notes"] == "crack p018_1" and data[0]["cells"]["minor"]["defect"] == "minor wording p018_1"
