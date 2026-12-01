"""Test 1e: thinking and worked-example options in rewalk/llm.py, the example choice, the message layout, the schemas, the sample and pass rules,
the context-limit handling and the cache. Fakes only: no models, no network."""
import io
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pytest  # noqa: E402
from PIL import Image  # noqa: E402

import test1e  # noqa: E402
from rewalk import llm  # noqa: E402

IM = [Image.new("RGB", (8, 8), c) for c in ("red", "green", "blue")]
PIC = [llm.data_url(im).split(",", 1)[1] for im in IM]


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def local(monkeypatch, reply, think=None, **kw):
    """Run llm.ask_json against a fake Ollama that answers `reply`; returns (request body, result or the exception)."""
    seen = []
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    for k in ("REWALK_VLM_TEMPERATURE", "REWALK_VLM_NUM_CTX", "REWALK_VLM_THINK"):
        monkeypatch.delenv(k, raising=False)

    def urlopen(req, timeout=None):
        seen.append(req.data)
        return Resp(json.dumps(reply).encode())
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    with llm.local_model("m", think=think):
        try:
            out = llm.ask_json("Q?", IM[:2], {"type": "object"}, **kw)
        except ValueError as e:
            out = e
    return json.loads(seen[0]), seen[0], out


OK = {"message": {"content": '{"choice": "A"}'}, "prompt_eval_count": 5, "eval_count": 3}


# ---------- rewalk/llm.py ----------

def test_requests_without_the_new_options_are_the_old_bytes(monkeypatch):
    _, raw, out = local(monkeypatch, OK)
    old = {"model": "m", "stream": False, "think": False, "format": {"type": "object"}, "options": {"num_ctx": 16384},
           "messages": [{"role": "user", "content": "Q?", "images": PIC[:2]}]}
    assert raw == json.dumps(old).encode()
    assert out["_usage"].keys() == {"tokens_in", "tokens_out", "seconds"}  # no thinking field unless thinking is on


def test_thinking_on_sends_think_true_and_records_the_thinking_length(monkeypatch):
    reply = {**OK, "message": {"content": '{"choice": "A"}', "thinking": "hmm, let me see"}}
    body, _, out = local(monkeypatch, reply, think=True)
    assert body["think"] is True and out["_usage"]["thinking_chars"] == len("hmm, let me see") and out["_usage"]["tokens_out"] == 3
    assert local(monkeypatch, reply, think=False)[0]["think"] is False


def test_the_think_switch_is_put_back(monkeypatch):
    monkeypatch.setenv("REWALK_VLM_THINK", "old")
    with llm.local_model("m", think=True):
        assert llm.os.environ["REWALK_VLM_THINK"] == "1"
    assert llm.os.environ["REWALK_VLM_THINK"] == "old"


def test_examples_come_before_the_real_messages_with_their_images(monkeypatch):
    ex = [{"role": "user", "content": "New photo:", "images": [IM[2]]}, {"role": "user", "content": "Q"}, {"role": "assistant", "content": '{"choice": "C"}'}]
    body, _, _ = local(monkeypatch, OK, examples=ex, labels=["New photo:", "Candidate A:"])
    assert body["messages"] == [{"role": "user", "content": "New photo:", "images": [PIC[2]]}, {"role": "user", "content": "Q"},
                                {"role": "assistant", "content": '{"choice": "C"}'},
                                {"role": "user", "content": "New photo:", "images": [PIC[0]]}, {"role": "user", "content": "Candidate A:", "images": [PIC[1]]},
                                {"role": "user", "content": "Q?"}]


def test_done_reason_length_is_an_invalid_answer_with_its_usage(monkeypatch):
    reply = {"message": {"content": '{"cho', "thinking": "x" * 40}, "done_reason": "length", "prompt_eval_count": 9, "eval_count": 32768}
    _, _, out = local(monkeypatch, reply, think=True)
    assert isinstance(out, llm.ContextFull) and isinstance(out, ValueError)
    assert out.usage["tokens_out"] == 32768 and out.usage["thinking_chars"] == 40


def test_azure_refuses_examples(monkeypatch):
    monkeypatch.delenv("REWALK_VLM_BASE_URL", raising=False)
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    with pytest.raises(ValueError):
        llm.ask_json("Q?", [], {}, examples=[{"role": "user", "content": "x"}])


# ---------- schemas and layout ----------

def test_schemas_have_the_reason_first_and_are_strict():
    p, v = test1e.picker_schema(5), test1e.verdict_schema()
    assert list(p["properties"]) == ["reason", "choice"] == p["required"] and p["properties"]["choice"]["enum"] == list("ABCDE") + ["none"]
    assert list(v["properties"]) == ["reason", "same_item", "verdict"] == v["required"]
    assert v["properties"]["verdict"]["enum"] == ["same", "worse", "repaired", "cant_tell"] and p["additionalProperties"] is v["additionalProperties"] is False


def test_picker_messages_one_image_each_then_the_question_then_the_answer():
    msgs = test1e.picker_messages(IM[0], IM[1:] * 2 + [IM[2]], answer="C")
    assert [m["content"] for m in msgs[:6]] == ["New photo:", "Candidate A:", "Candidate B:", "Candidate C:", "Candidate D:", "Candidate E:"]
    assert all(len(m["images"]) == 1 for m in msgs[:6]) and "images" not in msgs[6] and msgs[6]["role"] == "user" and "Candidate A to Candidate E" in msgs[6]["content"]
    assert msgs[7] == {"role": "assistant", "content": json.dumps({"reason": test1e.PICK_REASON, "choice": "C"})}
    assert json.loads(msgs[7]["content"]).keys() == {"reason", "choice"} and len(test1e.picker_messages(IM[0], IM[1:])) == 4  # no answer for a real question


def test_verdict_messages_labels_one_image_each_then_the_prompt():
    msgs = test1e.verdict_messages(IM[0], IM[1], " page text ", answer="repaired")
    assert [m["content"] for m in msgs[:2]] == ["Image 1:", "Image 2:"] and all(len(m["images"]) == 1 for m in msgs[:2])
    assert "page text" in msgs[2]["content"] and "images" not in msgs[2]
    assert json.loads(msgs[3]["content"]) == {"reason": test1e.VERDICT_REASON, "same_item": "yes", "verdict": "repaired"}
    assert list(json.loads(msgs[3]["content"])) == ["reason", "same_item", "verdict"]


# ---------- the examples and the sample ----------

def pq(key, acc, level="mild", real=True):
    return {"key": key, "level": level, "photo": key.split("/", 1)[1], "real": real, "acceptable": acc}


def test_picker_example_is_the_first_set_1_mild_or_hard_photo_with_its_right_report_photo_in_the_top_5_and_moves_it_to_c():
    qs = [pq("hard/set_2/a.jpg", {"x"}), pq("aligned/set_1/a.jpg", {"x"}, "aligned"), pq("mild/set_1/z.jpg", {"x"}),
          pq("hard/set_1/b.jpg", {"nope"}), pq("hard/set_1/c.jpg", {"x", "dup"}), pq("hard/set_1/d.jpg", None, real=False)]
    tops = {q["key"]: ["x", "b", "c", "d", "e"] for q in qs}
    tops["hard/set_1/c.jpg"] = ["p", "dup", "q", "r", "x"]
    q, ids = test1e.picker_example(qs, tops)
    assert q["key"] == "hard/set_1/c.jpg"  # sorted by key: hard/set_1/b has no right photo in its top 5, aligned and set_2 do not count
    assert ids == ["p", "q", "dup", "r", "x"] and tops["hard/set_1/c.jpg"] == ["p", "dup", "q", "r", "x"]  # swapped with C; the input is not changed
    q, ids = test1e.picker_example([pq("mild/set_1/k.jpg", {"x"})], {"mild/set_1/k.jpg": ["a", "b", "x", "d", "e"]})
    assert ids == ["a", "b", "x", "d", "e"]  # already at C
    assert test1e.picker_example([pq("mild/set_1/k.jpg", {"x"})], {"mild/set_1/k.jpg": list("abcde")}) is None


def vitem(level, set_, photo, expected, real=True, right=True):
    return {"key": f"{level}/{set_}/{photo}", "level": level, "set": set_, "photo": photo, "expected": expected, "real": real, "right": right}


def test_verdict_example_is_the_first_right_repaired_set_1_photo_by_set_then_name():
    items = [vitem("mild", "set_1", "b.jpg", "repaired", right=False), vitem("hard", "set_1", "c.jpg", "repaired"), vitem("mild", "set_1", "c.jpg", "repaired"),
             vitem("aligned", "set_1", "a.jpg", "worse"), vitem("mild", "set_2", "a.jpg", "repaired"), vitem("mild", "set_1", "a.jpg", "repaired", real=False)]
    assert test1e.verdict_example(items)["key"] == "mild/set_1/c.jpg"  # same name in two levels: level order breaks the tie
    assert test1e.verdict_example([vitem("mild", "set_1", "a.jpg", "same")]) is None


def test_verdict_sample_is_random_seed_0_of_the_sorted_keys_of_right_real_set_2_and_3_photos():
    items = [vitem(lv, s, f"{i}.jpg", "same") for lv in ("hard", "aligned", "mild") for s in ("set_1", "set_2", "set_3") for i in range(6)]
    items += [vitem("mild", "set_2", "x.jpg", "same", real=False), vitem("mild", "set_3", "y.jpg", "same", right=False)]
    got = [x["key"] for x in test1e.verdict_sample(items)]
    keys = sorted(x["key"] for x in items if x["set"] in ("set_2", "set_3") and x["real"] and x["right"])
    assert got == random.Random(0).sample(keys, 10) and len(set(got)) == 10 and not any("set_1" in k or "x.jpg" in k or "y.jpg" in k for k in got)


# ---------- pass rules ----------

def test_pass_rules():
    assert test1e.picker_passes(5) and not test1e.picker_passes(4)
    assert test1e.verdict_worth(7, 8) and not test1e.verdict_worth(7, 9) and not test1e.verdict_worth(6, 5) and test1e.verdict_worth(10, 3)
    assert test1e.best_setup({"T": 6, "TE": 7}) == "TE" and test1e.best_setup({"T": 7, "TE": 7}) == "T"  # a tie goes to T
    assert test1e.best_setup({"T": 4, "TE": 4}) is None and test1e.best_setup({"T": 5, "TE": 3}) == "T"


# ---------- invalid answers, the context limit and the cache ----------

def usage(s=1.0, out=10, think=0):
    return {"tokens_in": 100, "tokens_out": out, "seconds": s, "thinking_chars": think}


def test_twice_counts_a_context_limit_hit_as_invalid_and_asks_again():
    answers = iter([llm.ContextFull("full", usage(5, 32768, 900)), {"reason": "r", "choice": "B", "_usage": usage(2, 20, 50)}])

    def call():
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a
    r = test1e.twice(call, test1e.picker_valid)
    assert r["calls"] == 2 and not r["invalid"] and r["length_hits"] == 1 and r["answer"] == {"reason": "r", "choice": "B"}
    assert r["_usage"] == {"tokens_in": 200, "tokens_out": 32788, "seconds": 7.0, "thinking_chars": 950}  # both tries added up


def test_twice_two_failures_are_invalid_and_a_bad_letter_is_invalid():
    def full():
        raise llm.ContextFull("full", usage(3, 32768, 10))
    r = test1e.twice(full, test1e.picker_valid)
    assert r["invalid"] and r["answer"] is None and r["length_hits"] == 2 and r["_usage"]["seconds"] == 6
    r = test1e.twice(lambda: {"reason": "r", "choice": "F", "_usage": usage()}, test1e.picker_valid)
    assert r["invalid"] and r["calls"] == 2
    r = test1e.twice(lambda: {"reason": "r", "same_item": "yes", "verdict": "maybe", "_usage": usage()}, test1e.verdict_valid)
    assert r["invalid"]


def test_run_cache_caches_and_a_second_run_makes_no_call(tmp_path, monkeypatch):
    monkeypatch.setattr(test1e, "CACHE", tmp_path)
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    monkeypatch.delenv("REWALK_VLM_NUM_CTX", raising=False)
    calls = []

    def job(k):
        def fn(ask):
            calls.append(k)
            return test1e.twice(lambda: ask("p", [], {}), test1e.picker_valid)
        return fn
    ask = lambda *a, **k: {"reason": "r", "choice": "A", "_usage": usage()}  # noqa: E731
    items = [("k1", job("k1")), ("k2", job("k2")), ("k3", job("k3"))]
    assert set(test1e.run_cache("qwen3.5:4b", "picker", "T", items, "layout", ask, limit=2)) == {"k1", "k2"}  # the fit check's first calls
    assert set(test1e.run_cache("qwen3.5:4b", "picker", "T", items, "layout", ask)) == {"k1", "k2", "k3"} and calls == ["k1", "k2", "k3"]
    test1e.run_cache("qwen3.5:4b", "picker", "T", items, "layout", ask)
    assert calls == ["k1", "k2", "k3"]
    with pytest.raises(SystemExit):  # a different layout (example) must not reuse the cache
        test1e.run_cache("qwen3.5:4b", "picker", "T", [("k4", job("k4"))], "other layout", ask)
    assert (tmp_path / "qwen3.5-4b" / "picker" / "T" / "vlm.json").exists()
