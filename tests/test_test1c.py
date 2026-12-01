"""Test 1c: the rules' prompt, the frozen old prompt, the 20-photo sample, and the local-VLM env overrides. Fakes only: no models, no network."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pytest  # noqa: E402
from PIL import Image  # noqa: E402

import test1  # noqa: E402
import test1b  # noqa: E402
import test1c  # noqa: E402
from rewalk import llm, match  # noqa: E402
from test_test1b import fake_urlopen  # noqa: E402

RULES_PROMPT = ("Image 1 is a new photo of a building. After it come {k} candidate photos from an older report, in order: the first one after "
                "image 1 is candidate 1, the next is candidate 2, and so on up to candidate {k}. Which candidate shows the same building element "
                "in the same place as image 1? The item may have changed (damage, repair) and the camera may have moved a little. "
                "Answer with the candidate number from 1 to {k}, not the image number, or 0 if none of them shows it.")
OLD_PROMPT = ("Image 1 is a new photo of a building. Images 2 to {n} are candidate photos from an older report, numbered 1 to {k}. Which candidate "
              "shows the same building element in the same place as image 1? The item may have changed (damage, repair) and the camera may have "
              "moved a little. Answer with the candidate's number, or 0 if none of them shows it.")


def test_new_prompt_is_the_rules_text_and_formats_with_n_and_k():
    assert test1c.NEW_PROMPT == RULES_PROMPT
    out = test1c.NEW_PROMPT.format(n=6, k=5)
    assert "candidate 5" in out and "{" not in out


def test_old_prompt_is_frozen_in_test1():
    assert test1.VLM_PROMPT_OLD == OLD_PROMPT


def test_test1_and_test1b_send_the_frozen_prompt_even_if_match_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(match, "VLM_PROMPT", "CHANGED {n} {k}")
    seen = []

    def ask(prompt, images, schema):
        seen.append(prompt)
        return {"choice": 1, "_usage": {"tokens_in": 1, "tokens_out": 1, "seconds": 0.1}}
    monkeypatch.setattr(test1, "CACHE", tmp_path)
    monkeypatch.setattr(test1, "ALLOW_API", True)
    monkeypatch.setattr(test1.llm, "ask_json", ask)
    test1.vlm_picks([{"key": "q"}], {"q": ["a", "b"]}, {"q": None}, {"a": None, "b": None})
    test1b.vlm_picks("x", [{"key": "q"}], {"q": ["a", "b"]}, {"q": None}, {"a": None, "b": None}, allow=True, ask=ask)
    assert seen == [OLD_PROMPT.format(n=3, k=2)] * 2


def test_step1_sample_is_deterministic_and_independent_of_input_order():
    keys = [f"{lv}/set_{n}/{i:03d}.jpg" for lv in ("mild", "hard") for n in (2, 3) for i in range(26)]  # 104 keys
    a = test1c.step1_sample(keys)
    assert a == test1c.step1_sample(list(reversed(keys))) == test1c.step1_sample(keys)
    assert len(a) == len(set(a)) == 20 and set(a) <= set(keys)
    assert a[:3] == ["hard/set_3/023.jpg", "mild/set_3/019.jpg", "mild/set_2/001.jpg"]  # random.Random(0).sample on the sorted keys; pins the method


def test_step1_pass_rule():
    assert test1c.is_pass(10) and not test1c.is_pass(9)


# ---------- rewalk/llm.py: sampling and context overrides ----------

def local_body(monkeypatch, **env):
    for k in ("REWALK_VLM_TEMPERATURE", "REWALK_VLM_NUM_CTX"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    seen = []
    fake_urlopen(monkeypatch, seen)
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    with llm.local_model("m"):
        llm.ask_json("hi", [Image.new("RGB", (8, 8))], {"type": "object"})
    return seen[0][1]


def test_temperature_and_num_ctx_are_sent_only_when_set(monkeypatch):
    b = local_body(monkeypatch)
    assert b["options"] == {"num_ctx": 16384} and b["think"] is False  # default sampling: no temperature at all
    b = local_body(monkeypatch, REWALK_VLM_TEMPERATURE="0")
    assert b["options"] == {"num_ctx": 16384, "temperature": 0.0}       # "0" is a real value, as in Test 1b
    b = local_body(monkeypatch, REWALK_VLM_NUM_CTX="8192", REWALK_VLM_TEMPERATURE="0.5")
    assert b["options"] == {"num_ctx": 8192, "temperature": 0.5}


def test_test1b_keeps_temperature_zero_for_its_qwen_run():
    assert test1b.QWEN["REWALK_VLM_TEMPERATURE"] == "0"


def test_local_model_sets_and_restores_the_two_variables(monkeypatch):
    monkeypatch.setenv("REWALK_VLM_BASE_URL", "http://old")
    monkeypatch.delenv("REWALK_VLM_MODEL", raising=False)
    with llm.local_model("gemma"):
        assert llm.os.environ["REWALK_VLM_MODEL"] == "gemma" and llm.os.environ["REWALK_VLM_BASE_URL"] == "http://localhost:11434"
    assert llm.os.environ["REWALK_VLM_BASE_URL"] == "http://old" and "REWALK_VLM_MODEL" not in llm.os.environ


def test_run_model_caches_and_does_not_ask_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(test1c, "CACHE", tmp_path)
    calls = []

    def ask(prompt, images, schema):
        calls.append(prompt)
        return {"choice": 1, "_usage": {"tokens_in": 1, "tokens_out": 1, "seconds": 0.1}}
    qs = [{"key": "q"}]
    kw = dict(queries=qs, tops={"q": ["a"]}, qimg={"q": None}, gimg={"a": None}, ask=ask)
    assert test1c.run_model("qwen3.5:4b", **kw)["q|a"]["choice"] == 1
    test1c.run_model("qwen3.5:4b", **kw)
    assert calls == [RULES_PROMPT.format(k=1)]
    assert json.loads((tmp_path / "qwen3.5-4b" / "meta.json").read_text())["options"] == llm.local_options()
    (tmp_path / "qwen3.5-4b" / "meta.json").write_text(json.dumps({"prompt": "other"}))
    with pytest.raises(SystemExit):
        test1c.run_model("qwen3.5:4b", **kw)  # a cache made with another prompt is refused
