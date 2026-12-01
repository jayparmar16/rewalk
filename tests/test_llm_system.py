"""The optional system message: sent first when given, and no change to the request when not."""
import json
from rewalk import llm


class Resp:
    def __init__(self, body):
        self.body = body
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def read(self):
        return json.dumps({"message": {"content": "{}"}, "prompt_eval_count": 1, "eval_count": 1}).encode()


def bodies(monkeypatch, **kw):
    sent = []
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout=0: (sent.append(json.loads(req.data)), Resp(None))[1])
    monkeypatch.setattr(llm.json, "load", lambda r: json.loads(r.read()))
    with llm.local_model("m"):
        llm.ask_json("q", [], {"type": "object"}, **kw)
    return sent[0]["messages"]


def test_system_goes_first(monkeypatch):
    msgs = bodies(monkeypatch, system="S")
    assert msgs[0] == {"role": "system", "content": "S"} and msgs[-1]["content"] == "q"


def test_no_system_no_change(monkeypatch):
    assert bodies(monkeypatch) == [{"role": "user", "content": "q", "images": []}]
