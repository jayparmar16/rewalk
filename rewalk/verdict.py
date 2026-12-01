"""Compare an old report photo with its replacement and say same / worse / repaired / can't tell."""
SAME_ITEM = ["yes", "no", "unsure"]
VERDICT = ["same", "worse", "repaired", "cant_tell"]
SCHEMA = {
    "type": "object",
    "properties": {
        "same_item": {"type": "string", "enum": SAME_ITEM},
        "verdict": {"type": "string", "enum": VERDICT},
        "reason": {"type": "string"},
    },
    "required": ["same_item", "verdict", "reason"],
    "additionalProperties": False,
}
PROMPT = """You are checking a building condition assessment. Image 1 is an old photo from the report. \
Image 2 is a newer photo that may show the same item. Both may be AI-edited.

The text of the report page(s) the old photo is on:
---
{text}
---

Answer in JSON:
- same_item: "yes" if both photos show the same building element in the same place, "no" if not, "unsure" if you can't tell.
- verdict: "same" if its condition is unchanged, "worse" if it has deteriorated, "repaired" if it has been repaired, \
replaced or cleaned up, "cant_tell" if you can't compare them (use this whenever same_item is not "yes").
- reason: one short line saying what you see."""


def check(answer):
    """Raise ValueError unless `answer` has the three fields with allowed values."""
    if not isinstance(answer, dict):
        raise ValueError(f"not an object: {answer!r}")
    for key, allowed in (("same_item", SAME_ITEM), ("verdict", VERDICT)):
        if answer.get(key) not in allowed:
            raise ValueError(f"{key} must be one of {allowed}, got {answer.get(key)!r}")
    if not isinstance(answer.get("reason"), str) or not answer["reason"].strip():
        raise ValueError("reason must be a non-empty string")
    return {k: answer[k] for k in ("same_item", "verdict", "reason")} | {"usage": answer.get("_usage")}


def get_verdict(ask, old_image, new_image, page_text):
    """Ask the VLM (retry once if the answer is invalid). Returns {same_item, verdict, reason, usage}."""
    prompt = PROMPT.format(text=page_text.strip() or "(no text)")
    try:
        return check(ask(prompt, [old_image, new_image], SCHEMA))
    except ValueError:
        return check(ask(prompt, [old_image, new_image], SCHEMA))
