"""Test 1d: labelled images in rewalk/llm.py, the letter prompt and schema, the letter-to-candidate mapping and the best-prompt rule. Fakes only."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pytest  # noqa: E402
from PIL import Image  # noqa: E402

import test1c  # noqa: E402
import test1d  # noqa: E402
from rewalk import llm  # noqa: E402
from test_test1b import fake_urlopen  # noqa: E402

RULES_LETTER_PROMPT = ("Above are a new photo of a building and {k} candidate photos from an older report, labelled Candidate A to Candidate {last}. "
                       "Which candidate shows the same building element in the same place as the new photo? "
                       "The item may have changed (damage, repair) and the camera may have moved a little. "
                       "Answer with the candidate's letter, or \"none\" if none of them shows it.")
IMS = [Image.new("RGB", (8, 8), c) for c in ("red", "green")]
SCHEMA = {"type": "object"}


def local_env(monkeypatch):
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    monkeypatch.delenv("REWALK_VLM_TEMPERATURE", raising=False)
    monkeypatch.delenv("REWALK_VLM_NUM_CTX", raising=False)


def test_ollama_without_labels_is_the_old_request_byte_for_byte(monkeypatch):
    local_env(monkeypatch)
    raw = []

    def urlopen(req, timeout=None):
        raw.append(req.data)
        raise RuntimeError("stop")
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    with llm.local_model("m"), pytest.raises(RuntimeError):
        llm.ask_json("Q?", IMS, SCHEMA)
    old = {"model": "m", "stream": False, "think": False, "format": SCHEMA, "options": {"num_ctx": 16384},
           "messages": [{"role": "user", "content": "Q?", "images": [llm.data_url(im).split(",", 1)[1] for im in IMS]}]}
    assert raw[0] == json.dumps(old).encode()


def test_ollama_labels_make_one_message_per_image_then_the_prompt(monkeypatch):
    local_env(monkeypatch)
    seen = []
    fake_urlopen(monkeypatch, seen)
    with llm.local_model("m"):
        llm.ask_json("Q?", IMS, SCHEMA, labels=["New photo:", "Candidate A:"])
    pics = [llm.data_url(im).split(",", 1)[1] for im in IMS]
    assert seen[0][1]["messages"] == [{"role": "user", "content": "New photo:", "images": [pics[0]]},
                                      {"role": "user", "content": "Candidate A:", "images": [pics[1]]},
                                      {"role": "user", "content": "Q?"}]


def azure_messages(monkeypatch, **kw):
    monkeypatch.delenv("REWALK_VLM_BASE_URL", raising=False)
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    monkeypatch.setenv("AZURE_OPENAI_CHAT_ENDPOINT", "https://x.example.com/p")
    monkeypatch.setenv("AZURE_OPENAI_CHAT_API_KEY", "k")
    monkeypatch.setenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "dep")
    sent = []

    class Resp:
        choices = [type("C", (), {"message": type("M", (), {"content": '{"choice": 1}'})})]
        usage = type("U", (), {"prompt_tokens": 1, "completion_tokens": 1})

    class Fake:
        def __init__(self, **k):
            self.chat = type("Chat", (), {"completions": self})

        def create(self, **k):
            sent.append(k)
            return Resp
    monkeypatch.setattr(llm, "OpenAI", Fake)
    monkeypatch.setattr(llm, "_client", None)
    llm.ask_json("Q?", IMS, SCHEMA, **kw)
    return sent[0]["messages"]


def img(im):
    return {"type": "image_url", "image_url": {"url": llm.data_url(im)}}


def test_azure_without_labels_is_the_old_request(monkeypatch):
    assert azure_messages(monkeypatch) == [{"role": "user", "content": [{"type": "text", "text": "Q?"}, img(IMS[0]), img(IMS[1])]}]


def test_azure_labels_interleave_label_and_image_then_the_prompt(monkeypatch):
    got = azure_messages(monkeypatch, labels=["New photo:", "Candidate A:"])
    assert got == [{"role": "user", "content": [{"type": "text", "text": "New photo:"}, img(IMS[0]), {"type": "text", "text": "Candidate A:"}, img(IMS[1]),
                                                {"type": "text", "text": "Q?"}]}]


# ---------- the rules' letter prompt, schema and mapping ----------

def test_letter_prompt_is_the_rules_text():
    assert test1d.LETTER_PROMPT == RULES_LETTER_PROMPT
    p, _ = test1d.ask_for("letters", None, 5)
    assert p == RULES_LETTER_PROMPT.format(k=5, last="E") and "{" not in p


def test_letter_labels_and_schema():
    assert test1d.letter_labels(5) == ["New photo:", "Candidate A:", "Candidate B:", "Candidate C:", "Candidate D:", "Candidate E:"]
    assert test1d.letter_schema(5) == {"type": "object", "properties": {"choice": {"type": "string", "enum": ["A", "B", "C", "D", "E", "none"]}},
                                       "required": ["choice"], "additionalProperties": False}
    assert test1d.letter_schema(3)["properties"]["choice"]["enum"] == ["A", "B", "C", "none"]


def test_letter_maps_to_megaloc_rank_and_none_is_no_match():
    assert [test1d.letter_to_choice(x, 5) for x in "ABCDE"] == [1, 2, 3, 4, 5]
    assert test1d.letter_to_choice("none", 5) == 0
    assert test1d.letter_to_choice("F", 5) is None and test1d.letter_to_choice("", 5) is None and test1d.letter_to_choice(2, 5) is None
    assert test1d.letter_to_choice("D", 3) is None  # beyond the candidates that were shown


def test_run_model_sends_labels_scores_by_rank_and_asks_again_on_a_bad_letter(tmp_path, monkeypatch):
    monkeypatch.setattr(test1d, "CACHE", tmp_path / "d")
    monkeypatch.setattr(test1c, "CACHE", tmp_path / "c")  # no Test 1c answers to reuse
    seen, answers = [], iter(["Z", "C", "none"])

    def ask(prompt, images, schema, labels=None):
        seen.append((prompt, labels, schema))
        return {"choice": next(answers), "_usage": {"tokens_in": 1, "tokens_out": 1, "seconds": 0.1}}
    qs = [{"key": "q1"}, {"key": "q2"}]
    tops = {"q1": list("abcde"), "q2": list("abcde")}
    args = ("qwen3.5:4b", "letters", qs, tops, {"q1": None, "q2": None}, dict.fromkeys("abcde"))
    cache = test1d.run_model(*args, ask=ask)
    assert cache["q1|a,b,c,d,e"]["choice"] == 3 and cache["q1|a,b,c,d,e"]["calls"] == 2  # "Z" is invalid, asked once more, then C
    assert cache["q2|a,b,c,d,e"]["choice"] == 0 and not cache["q2|a,b,c,d,e"]["invalid"]
    assert seen[0][1] == test1d.letter_labels(5) and seen[0][2] == test1d.letter_schema(5)
    test1d.run_model(*args, ask=ask)
    assert len(seen) == 3  # cached: nothing asked again


def test_number_prompt_gets_no_labels_and_reuses_test1c_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(test1d, "CACHE", tmp_path / "d")
    monkeypatch.setattr(test1c, "CACHE", tmp_path / "c")
    old = tmp_path / "c" / "qwen3.5-4b"
    old.mkdir(parents=True)
    ans = {"choice": 2, "calls": 1, "invalid": False, "_usage": {"tokens_in": 1, "tokens_out": 1, "seconds": 0.1}}
    (old / "vlm.json").write_text(json.dumps({"q1|a,b": ans}))
    (old / "meta.json").write_text(json.dumps({"prompt": test1c.NEW_PROMPT}))
    seen = []

    def ask(prompt, images, schema, labels=None):
        seen.append(labels)
        return {"choice": 1, "_usage": {"tokens_in": 1, "tokens_out": 1, "seconds": 0.1}}
    qs, tops = [{"key": "q1"}, {"key": "q2"}], {"q1": ["a", "b"], "q2": ["a", "b"]}
    cache = test1d.run_model("qwen3.5:4b", "numbers", qs, tops, dict.fromkeys(["q1", "q2"]), dict.fromkeys("ab"), ask=ask)
    assert cache["q1|a,b"]["choice"] == 2 and seen == [None]  # q1 reused, only q2 asked, without labels
    more = test1d.run_model("qwen3.5:4b", "numbers", qs + [{"key": "q3"}], {**tops, "q3": ["a"]}, {"q3": None}, {}, ask=ask, calls=False)
    assert len(more) == 2 and len(seen) == 1  # calls=False asks nothing even when answers are missing


def test_best_prompt_more_right_wins_a_tie_goes_to_letters_and_it_must_pass():
    assert test1d.best_prompt({"letters": 12, "numbers": 15}) == "numbers"
    assert test1d.best_prompt({"letters": 12, "numbers": 12}) == "letters"
    assert test1d.best_prompt({"numbers": 12, "letters": 12}) == "letters"
    assert test1d.best_prompt({"letters": 10}) == "letters" and test1d.best_prompt({"letters": 9, "numbers": 9}) is None
    assert test1d.best_prompt({}) is None
