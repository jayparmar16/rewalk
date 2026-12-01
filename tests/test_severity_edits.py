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
