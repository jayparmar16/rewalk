"""Test 1b's scoring helpers (scripts/test1b.py) and the local-VLM switch in rewalk/llm.py, with fakes: no models, no network."""
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PIL import Image  # noqa: E402

import test1b  # noqa: E402
from rewalk import llm  # noqa: E402


def test_auroc_known_cases():
    assert test1b.auroc(np.array([0.9, 0.8]), np.array([0.1, 0.2])) == 1.0
    assert test1b.auroc(np.array([0.1]), np.array([0.9])) == 0.0
    # pos 3 and 1 against neg 2: (3>2) counts 1, (1<2) counts 0, so 0.5
    assert test1b.auroc(np.array([3.0, 1.0]), np.array([2.0])) == 0.5
    # ties count half: pos [1, 2], neg [1, 1]: 0.5 + 0.5 + 1 + 1 = 3 of 4 pairs
    assert test1b.auroc(np.array([1.0, 2.0]), np.array([1.0, 1.0])) == 0.75
    assert np.isnan(test1b.auroc(np.array([]), np.array([1.0])))


def rows():
    # scene A: 2 photos both ok; scene B: 2 photos both not ok; a decoy is its own scene
    return [{"item_id": "A", "real": True, "key": "a1", "ok": True}, {"item_id": "A", "real": True, "key": "a2", "ok": True},
            {"item_id": "B", "real": True, "key": "b1", "ok": False}, {"item_id": "B", "real": True, "key": "b2", "ok": False},
            {"item_id": "", "real": False, "key": "d1", "ok": True}]


def test_scene_units_group_by_item_and_decoys_alone():
    assert sorted(test1b.scene_units(rows(), "ok")) == [[0, 2], [1, 1], [2, 2]]
    assert sorted(test1b.scene_units(rows(), "ok", real_only=True)) == [[0, 2], [2, 2]]


def test_bootstrap_is_deterministic_and_resamples_whole_scenes():
    units = test1b.scene_units(rows(), "ok", real_only=True)  # two scenes: 2/2 and 0/2
    assert test1b.bootstrap_ci(units) == test1b.bootstrap_ci(units)
    # a draw takes whole scenes, so the pooled rate is 0, 0.5 or 1 (never a per-photo mix such as 0.25); 2000 draws hit both ends
    assert test1b.bootstrap_ci(units) == (0.0, 1.0)
    # one scene of 3 of 4 photos, five times over: every draw gives exactly 0.75, so there is no spread
    assert test1b.bootstrap_ci([[3, 4]] * 5) == (0.75, 0.75)
    # 3 scenes of 1/1, 1/1, 0/2: whole-scene draws can give 0, 1/3 (one 0/2 + ... ) etc.; per-photo draws could not give a rate of 0 here with 2 good scenes
    lo, hi = test1b.bootstrap_ci([[1, 1], [1, 1], [0, 2]], draws=500, seed=3)
    assert 0.0 <= lo <= hi <= 1.0


def test_drop_negative_twins():
    g = [{"source_sha256s": ["h1"]}, {"source_sha256s": ["h2", "h3"]}, {"source_sha256s": ["h4"]}, {"source_sha256s": ["h5"]}]
    thumbs = np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [0.6, 0.8]])
    neg_thumbs = np.array([[0.0, 1.0], [0.8, 0.6]])  # correlations with the 4 photos: photo 1 is 1.0 with negative 0; photo 3 is 0.96 with negative 1
    keep, removed = test1b.drop_negative_twins(g, thumbs, {"h3"}, neg_thumbs)
    assert removed == [1, 3] and keep == [0, 2]
    # a matching hash alone is enough, whatever the thumbnails say
    keep, removed = test1b.drop_negative_twins(g[:1], thumbs[:1], {"h1"}, neg_thumbs[:1])
    assert removed == [0] and keep == []
    keep, removed = test1b.drop_negative_twins(g[:1], thumbs[:1], {"zz"}, neg_thumbs[:1])
    assert removed == [] and keep == [0]


def test_ask_twice_retries_once_then_counts_no_match():
    def answers(*seq):
        it = iter(seq)

        def ask(prompt, images, schema):
            a = next(it)
            if isinstance(a, Exception):
                raise a
            return a
        return ask
    use = {"_usage": {"tokens_in": 10, "tokens_out": 2, "seconds": 1.0}}
    ok = test1b.ask_twice(answers({"choice": 3, **use}), "p", [])
    assert (ok["choice"], ok["calls"], ok["invalid"]) == (3, 1, False)
    again = test1b.ask_twice(answers({"choice": 9, **use}, {"choice": 2, **use}), "p", [])
    assert (again["choice"], again["calls"], again["invalid"], again["_usage"]["tokens_in"]) == (2, 2, False, 20)
    bad = test1b.ask_twice(answers(json.JSONDecodeError("x", "y", 0), {"nope": 1, **use}), "p", [])
    assert (bad["choice"], bad["calls"], bad["invalid"]) == (0, 2, True)


def test_luna_without_allow_makes_no_call(tmp_path, monkeypatch):
    monkeypatch.setattr(test1b.test1, "CACHE", tmp_path)
    cache, missing = test1b.vlm_picks("luna", [{"key": "q"}], {"q": ["a"]}, {}, {}, allow=False, ask=lambda *a: pytest.fail("called"))
    assert cache == {} and missing == 1


def test_call_cap_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(test1b.test1, "CACHE", tmp_path)

    def ask(*a):
        return {"choice": 1, "_usage": {"tokens_in": 1, "tokens_out": 1, "seconds": 0.1}}
    qs = [{"key": f"q{i}"} for i in range(3)]
    imgs = {q["key"]: None for q in qs} | {"a": None}
    with pytest.raises(SystemExit, match="cap"):
        test1b.vlm_picks("x", qs, {q["key"]: ["a"] for q in qs}, imgs, imgs, allow=True, ask=ask, cap=2)
    assert len(json.loads((tmp_path / "vlm_x.json").read_text())) == 2  # the two answers made before the cap are kept


def test_pass_rule():
    _, winner, text = test1b.pass_rule({"first": 100, "lg": 90, "luna": None}, 100)
    assert winner is None and "Not decided" in text
    assert test1b.pass_rule({"first": 97, "lg": 97, "luna": 98}, 100)[1] == "first"  # a tie goes to the first choice
    assert test1b.pass_rule({"first": 95, "lg": 96, "luna": 98}, 100)[1] == "lg"
    assert test1b.pass_rule({"first": 80, "lg": 85, "luna": 99}, 100)[1] == "luna"


# ---------- rewalk/llm.py: the local VLM switch ----------

def fake_urlopen(monkeypatch, seen):
    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(req, timeout=None):
        seen.append((req.full_url, json.loads(req.data)))
        return Resp(json.dumps({"message": {"content": '{"choice": 2}'}, "prompt_eval_count": 7, "eval_count": 3}).encode())
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)


def test_local_vlm_env_switch(monkeypatch):
    seen = []
    fake_urlopen(monkeypatch, seen)
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    monkeypatch.setenv("REWALK_VLM_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("REWALK_VLM_MODEL", "qwen3.5:4b")
    schema = {"type": "object"}
    out = llm.ask_json("hi", [Image.new("RGB", (8, 8))], schema)
    url, body = seen[0]
    assert url == "http://localhost:11434/api/chat"  # the /v1 suffix is accepted; the native endpoint is used
    assert body["model"] == "qwen3.5:4b" and body["think"] is False and body["format"] == schema and not body["stream"]
    assert len(body["messages"][0]["images"]) == 1
    assert out["choice"] == 2 and out["_usage"]["tokens_in"] == 7 and out["_usage"]["tokens_out"] == 3 and "seconds" in out["_usage"]


def test_azure_path_unchanged_when_unset_and_clients_do_not_leak(monkeypatch):
    monkeypatch.delenv("REWALK_VLM_BASE_URL", raising=False)
    monkeypatch.delenv("REWALK_VLM_MODEL", raising=False)
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    monkeypatch.setenv("AZURE_OPENAI_CHAT_ENDPOINT", "https://x.example.com/openai/deployments/d/chat?api-version=1")
    monkeypatch.setenv("AZURE_OPENAI_CHAT_API_KEY", "k")
    monkeypatch.setenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "dep")
    calls = []

    class Msg:
        content = '{"choice": 4}'

    class Resp:
        choices = [type("C", (), {"message": Msg})]
        usage = type("U", (), {"prompt_tokens": 5, "completion_tokens": 1})

    class Fake:
        def __init__(self, **kw):
            calls.append(kw)
            self.chat = type("Chat", (), {"completions": self})

        def create(self, **kw):
            calls.append(kw)
            return Resp
    monkeypatch.setattr(llm, "OpenAI", Fake)
    monkeypatch.setattr(llm, "_client", None)
    urls = []
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: urls.append(a))
    assert llm.ask_json("hi", [], {"type": "object"})["choice"] == 4
    assert calls[0]["base_url"] == "https://x.example.com/openai/v1/" and calls[1]["model"] == "dep"
    assert "response_format" in calls[1] and "think" not in calls[1] and not urls
    # switch to local and back: the cached Azure client is neither used nor replaced by the local mode
    urls.clear()
    fake_urlopen(monkeypatch, urls)
    monkeypatch.setenv("REWALK_VLM_BASE_URL", "http://localhost:11434")
    monkeypatch.setenv("REWALK_VLM_MODEL", "m")
    assert llm.ask_json("hi", [], {"type": "object"})["choice"] == 2 and len(urls) == 1
    cached = llm._client
    monkeypatch.delenv("REWALK_VLM_BASE_URL")
    assert llm.ask_json("hi", [], {"type": "object"})["choice"] == 4
    assert llm._client is cached and len(calls) == 3  # one client + two Azure requests; no new Azure client was built
