"""The one place that talks to the VLM. Everything else gets `ask_json` passed in, so tests can fake it."""
import base64
import io
import json
import os
import time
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


_client = None


def ask_json(prompt, images, schema):
    """Ask the VLM `prompt` about PIL `images`; returns a dict matching `schema`,
    plus `_usage` = {tokens_in, tokens_out, seconds}."""
    global _client
    if _client is None:
        load_env()
        url = urlsplit(os.environ["AZURE_OPENAI_CHAT_ENDPOINT"])  # keep https://<resource>.<domain> only
        _client = OpenAI(base_url=f"{url.scheme}://{url.netloc}/openai/v1/",
                         api_key=os.environ["AZURE_OPENAI_CHAT_API_KEY"], max_retries=MAX_RETRIES)
    content = [{"type": "text", "text": prompt}]
    content += [{"type": "image_url", "image_url": {"url": data_url(im)}} for im in images]
    start = time.time()
    resp = _client.chat.completions.create(
        model=os.environ["AZURE_OPENAI_CHAT_DEPLOYMENT"],
        messages=[{"role": "user", "content": content}],
        response_format={"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}},
    )
    out = json.loads(resp.choices[0].message.content)
    out["_usage"] = {"tokens_in": resp.usage.prompt_tokens, "tokens_out": resp.usage.completion_tokens,
                     "seconds": round(time.time() - start, 2)}
    return out
