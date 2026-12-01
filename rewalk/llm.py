"""The one place that talks to the VLM. Everything else gets `ask_json` passed in, so tests can fake it."""
import base64
import io
import json
import os
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from openai import OpenAI

MAX_SIDE = 1024  # images are shrunk to this long side before sending
MAX_RETRIES = 5  # the OpenAI client's own retries; scripts/test2.py sets 0 so that it can count every call


def load_env(path=None):
    """Read KEY=VALUE lines from .env without overriding what's already set."""
    path = Path(path or Path(__file__).parent.parent / ".env")
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def data_url(im):
    im = im.copy()
    im.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


_client = None  # the Azure client only; the local (Ollama) mode below makes no client, so the two modes never share one
LOCAL_CTX = 16384  # ponytail: Ollama loads the model's full 262144-token context by default (10 GB, half on the CPU); 6 images fit easily in 16k


def local_options():
    """Ollama options: num_ctx LOCAL_CTX unless REWALK_VLM_NUM_CTX is set; temperature only if REWALK_VLM_TEMPERATURE is set
    (unset = the model's own default sampling, as Azure's models have)."""
    opts = {"num_ctx": int(os.environ.get("REWALK_VLM_NUM_CTX") or LOCAL_CTX)}
    if os.environ.get("REWALK_VLM_TEMPERATURE"):
        opts["temperature"] = float(os.environ["REWALK_VLM_TEMPERATURE"])
    return opts


@contextmanager
def local_model(model, base_url="http://localhost:11434", think=None):
    """Inside the block ask_json talks to this local Ollama model; afterwards the variables are put back as they were.
    think=True/False also sets REWALK_VLM_THINK (None leaves it alone)."""
    keys = ("REWALK_VLM_BASE_URL", "REWALK_VLM_MODEL", "REWALK_VLM_THINK")
    old = {k: os.environ.get(k) for k in keys}
    os.environ.update(zip(keys, (base_url, model)))
    if think is not None:
        os.environ["REWALK_VLM_THINK"] = "1" if think else "0"
    try:
        yield
    finally:
        for k, v in old.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


class ContextFull(ValueError):
    """Ollama stopped with done_reason "length" (the context ran out, often in the middle of thinking): not a usable answer."""

    def __init__(self, msg, usage):
        super().__init__(msg)
        self.usage = usage


def _ask_local(base_url, model, prompt, images, schema, labels=None, examples=None):
    """Ollama's own /api/chat. The OpenAI-style /v1 endpoint takes the schema and `reasoning_effort: none`, but cannot set the
    context size, so with this machine's OLLAMA_CONTEXT_LENGTH the model loads with 262144 tokens of context and spills to the CPU (very slow)."""
    pics = [data_url(im).split(",", 1)[1] for im in images]
    if labels:  # one message per (label, image), then the prompt
        messages = [{"role": "user", "content": lab, "images": [p]} for lab, p in zip(labels, pics)] + [{"role": "user", "content": prompt}]
    else:
        messages = [{"role": "user", "content": prompt, "images": pics}]
    if examples:  # earlier turns shown before the real messages: {"role", "content", optional "images": [PIL]}
        messages = [{"role": e["role"], "content": e["content"], **({"images": [data_url(im).split(",", 1)[1] for im in e["images"]]} if e.get("images") else {})}
                    for e in examples] + messages
    think = os.environ.get("REWALK_VLM_THINK") in ("1", "true")  # off unless asked
    body = {"model": model, "stream": False, "think": think, "format": schema,  # the schema is enforced
            "options": local_options(), "messages": messages}
    host = base_url.rstrip("/").removesuffix("/v1")  # accepts http://localhost:11434 or http://localhost:11434/v1
    req = urllib.request.Request(host + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    start = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        resp = json.load(r)
    usage = {"tokens_in": resp.get("prompt_eval_count", 0), "tokens_out": resp.get("eval_count", 0),  # tokens_out = eval_count (thinking included)
             "seconds": round(time.time() - start, 2)}
    if think:
        usage["thinking_chars"] = len(resp["message"].get("thinking") or "")
    if resp.get("done_reason") == "length":
        raise ContextFull("the context ran out before the answer was complete", usage)
    out = json.loads(resp["message"]["content"])
    out["_usage"] = usage
    return out


def ask_json(prompt, images, schema, labels=None, examples=None, system=None):
    """Ask the VLM `prompt` about PIL `images`; returns a dict matching `schema`,
    plus `_usage` = {tokens_in, tokens_out, seconds}. `labels` (one text per image, optional): each label is sent right before its
    image and the prompt comes last; without it the prompt comes first and then the images, as always.
    If REWALK_VLM_BASE_URL and REWALK_VLM_MODEL are set (e.g. http://localhost:11434 and qwen3.5:4b), a local Ollama model
    answers, with thinking off, instead of Azure. Sampling is the model's default unless REWALK_VLM_TEMPERATURE is set;
    REWALK_VLM_NUM_CTX overrides the context size. REWALK_VLM_THINK=1 turns thinking on (local only; `_usage` then has thinking_chars).
    `examples` (local only): earlier turns {"role", "content", optional "images"} sent before the real messages.
    `system` (optional): a system message sent first; without it the request is unchanged.
    REWALK_VLM_REASONING (Azure only; e.g. "high") sends `reasoning_effort`; unset sends nothing (the model's default).
    REWALK_VLM_DETAIL (Azure, labelled images only; e.g. "high") sets each image's `detail`; unset sends nothing."""
    global _client
    load_env()
    if os.environ.get("REWALK_VLM_BASE_URL"):
        if system:
            examples = [{"role": "system", "content": system}] + (examples or [])
        return _ask_local(os.environ["REWALK_VLM_BASE_URL"], os.environ["REWALK_VLM_MODEL"], prompt, images, schema, labels, examples)
    if examples:
        raise ValueError("examples are for local models only")
    if _client is None:
        url = urlsplit(os.environ["AZURE_OPENAI_CHAT_ENDPOINT"])  # keep https://<resource>.<domain> only
        _client = OpenAI(base_url=f"{url.scheme}://{url.netloc}/openai/v1/",
                         api_key=os.environ["AZURE_OPENAI_CHAT_API_KEY"], max_retries=MAX_RETRIES)
    if labels:  # [label, image, label, image, ..., prompt] in one message
        detail = {"detail": os.environ["REWALK_VLM_DETAIL"]} if os.environ.get("REWALK_VLM_DETAIL") else {}  # unset: the API's default (auto)
        content = [part for lab, im in zip(labels, images) for part in ({"type": "text", "text": lab}, {"type": "image_url", "image_url": {"url": data_url(im), **detail}})]
        content.append({"type": "text", "text": prompt})
    else:
        content = [{"type": "text", "text": prompt}]
        content += [{"type": "image_url", "image_url": {"url": data_url(im)}} for im in images]
    start = time.time()
    extra = {"reasoning_effort": os.environ["REWALK_VLM_REASONING"]} if os.environ.get("REWALK_VLM_REASONING") else {}  # unset: the model's default
    resp = _client.chat.completions.create(
        model=os.environ["AZURE_OPENAI_CHAT_DEPLOYMENT"], **extra,
        messages=([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": content}],
        response_format={"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}},
    )
    out = json.loads(resp.choices[0].message.content)
    out["_usage"] = {"tokens_in": resp.usage.prompt_tokens, "tokens_out": resp.usage.completion_tokens,
                     "seconds": round(time.time() - start, 2)}
    details = getattr(resp.usage, "completion_tokens_details", None)
    if extra and details is not None:  # only with REWALK_VLM_REASONING, so other callers' usage stays as it was
        out["_usage"]["reasoning_tokens"] = getattr(details, "reasoning_tokens", 0) or 0
    return out
