#!/usr/bin/env python3
"""PROTOTYPE: try capture variations (angle, distance, zoom, blur) on 3 report photos.

Starts from the v2 "worse" edits in data/test_set/ (so we can see whether damage survives),
makes AI viewpoint passes and code-only variants, and writes data/pilot_v3/ with an
answer_key.csv the viewer can show. Throwaway: the full generator comes after we pick.

    .venv/bin/python -I scripts/pilot_capture_variations.py <project_root>
"""
import base64
import csv
import io
import os
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import cv2
import numpy as np
from openai import OpenAI
from PIL import Image, ImageFilter, ImageOps

PHOTOS = ["B2011-01_5.jpeg", "B2031-02_1.jpeg", "G2031-02_3.jpeg"]  # wall close-up, entrance, paving
KEEP = ("This is the same real place. Keep every building element and material, and every crack, stain "
        "and defect, exactly as it is; only the camera moves. It must look like an ordinary phone photo. "
        "Do not add people, text or license plates.")
AI_VIEWS = {
    "ai_angle_15": "Show this scene photographed by someone standing about 1.5 metres to the left of the "
                   "original camera, turned about 15 degrees so they still face the same spot.",
    "ai_angle_30": "Show this scene photographed by someone standing about 3 metres to the right of the "
                   "original camera, turned about 30 degrees so they still face the same spot.",
    "ai_step_back": "Show this scene photographed from about two steps further back, so more of the "
                    "surroundings is in view.",
    "ai_step_closer": "Show this scene photographed from about one step closer, so the main element "
                      "fills more of the frame.",
}


def load_env(path):
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def ai_view(client, model, im, prompt):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    resp = client.images.edit(model=model, image=("photo.png", buf.getvalue(), "image/png"),
                              prompt=f"{prompt} {KEEP}", size="1536x1024", quality="medium", input_fidelity="low")
    out = Image.open(io.BytesIO(base64.b64decode(resp.data[0].b64_json))).convert("RGB")
    out = ImageOps.fit(out, (round(out.height * im.width / im.height), out.height))
    return out, resp.usage


def yaw(im, degrees):
    """Turn the camera about its vertical axis (exact for flat surfaces), then crop away the empty edges."""
    a = np.asarray(im)
    h, w = a.shape[:2]
    f = w  # focal length for a ~53 degree field of view, typical of a phone
    k = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]])
    t = np.radians(degrees)
    r = np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]])
    hom = k @ r @ np.linalg.inv(k)
    centre = cv2.perspectiveTransform(np.float32([[[w / 2, h / 2]]]), hom)[0, 0]
    hom = np.array([[1, 0, w / 2 - centre[0]], [0, 1, h / 2 - centre[1]], [0, 0, 1]]) @ hom  # keep the centre still
    warped = cv2.warpPerspective(a, hom, (w, h), flags=cv2.INTER_CUBIC)
    # Largest box inside the warped corners, then trimmed to the photo's shape.
    c = cv2.perspectiveTransform(np.float32([[[0, 0], [w, 0], [w, h], [0, h]]]), hom)[0]
    x0, x1 = max(c[0, 0], c[3, 0], 0), min(c[1, 0], c[2, 0], w)
    y0, y1 = max(c[0, 1], c[1, 1], 0), min(c[2, 1], c[3, 1], h)
    bw, bh = x1 - x0, y1 - y0
    if bw / bh > w / h:
        x0, x1 = x0 + (bw - bh * w / h) / 2, x1 - (bw - bh * w / h) / 2
    else:
        y0, y1 = y0 + (bh - bw * h / w) / 2, y1 - (bh - bw * h / w) / 2
    return Image.fromarray(warped).crop((int(x0), int(y0), int(x1), int(y1))).resize((w, h), Image.LANCZOS)


def zoom(im, overlap, dx=0.1, dy=0.05):
    """Keep `overlap` of the frame (off-centre, like a re-framed shot) and scale back up."""
    w, h = im.size
    cw, ch = int(w * overlap), int(h * overlap)
    x0 = int((w - cw) * (0.5 + dx)); y0 = int((h - ch) * (0.5 + dy))
    return im.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.LANCZOS)


def motion_blur(im, length_frac=0.012, angle=20):
    a = np.asarray(im)
    n = max(3, int(im.width * length_frac))
    kernel = np.zeros((n, n), np.float32)
    kernel[n // 2, :] = 1
    rot = cv2.getRotationMatrix2D((n / 2 - 0.5, n / 2 - 0.5), angle, 1)
    kernel = cv2.warpAffine(kernel, rot, (n, n))
    kernel /= kernel.sum()
    return Image.fromarray(cv2.filter2D(a, -1, kernel))


def defocus(im, radius_frac=0.004):
    return im.filter(ImageFilter.GaussianBlur(max(1, im.width * radius_frac)))


def main(root):
    load_env(root / ".env")
    url = urlsplit(os.environ["AZURE_OPENAI_ENDPOINT"])
    client = OpenAI(base_url=f"{url.scheme}://{url.netloc}/openai/v1/", api_key=os.environ["AZURE_OPENAI_API_KEY"],
                    max_retries=5)
    model = os.environ["AZURE_OPENAI_IMAGE_DEPLOYMENT"]
    v2 = list(csv.DictReader(open(root / "data/test_set/answer_key.csv")))
    out_dir = root / "data/pilot_v3"
    (out_dir / "set_1").mkdir(parents=True, exist_ok=True)

    rows = []
    def add(source, edit, im, prompt="", usage=None):
        photo = f"set_1/{secrets.token_hex(4)}.jpg"
        im.save(out_dir / photo, "JPEG", quality=90)
        rows.append(dict(photo=photo, set=1, report_photo=source, item_id="", expected_verdict="worse", edit=edit,
                         source=source, prompt=prompt, model=model if usage else "code", checked="", notes="",
                         input_tokens=getattr(usage, "input_tokens", ""), output_tokens=getattr(usage, "output_tokens", "")))

    jobs = []
    with ThreadPoolExecutor(4) as pool:
        for name in PHOTOS:
            source = f"data/old_photos/meridian_2018/{name}"
            base_row = next(r for r in v2 if r["source"] == source and r["edit"] == "worse")
            base = Image.open(root / "data/test_set" / base_row["photo"]).convert("RGB")
            add(source, "0_base_v2_worse", base, base_row["prompt"])
            add(source, "code_yaw_15", yaw(base, 15))
            add(source, "code_yaw_30", yaw(base, -30))
            add(source, "code_zoom_75", zoom(base, 0.75))
            add(source, "code_zoom_50", zoom(base, 0.5, dx=-0.15))
            add(source, "code_motion_blur", motion_blur(base))
            add(source, "code_defocus", defocus(base))
            for edit, prompt in AI_VIEWS.items():
                jobs.append((source, edit, prompt, pool.submit(ai_view, client, model, base, prompt)))
        for source, edit, prompt, job in jobs:
            try:
                im, usage = job.result()
            except Exception as e:
                print("FAILED", source, edit, e)
                continue
            add(source, edit, im, prompt, usage)
            if edit == "ai_angle_15":  # the realistic combo: moved camera plus a little blur
                add(source, "combo_ai_angle_15_blur", defocus(motion_blur(im, 0.008)))
            print("made", source.split("/")[-1], edit, usage.input_tokens, usage.output_tokens)

    with open(out_dir / "answer_key.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "pilot photos in", out_dir)


def main_conditions(root, bases=("same", "repaired")):
    """Pilot 2: do 'same' and 'repaired' keep their condition through the proposed mild and hard re-shoots?"""
    load_env(root / ".env")
    url = urlsplit(os.environ["AZURE_OPENAI_ENDPOINT"])
    client = OpenAI(base_url=f"{url.scheme}://{url.netloc}/openai/v1/", api_key=os.environ["AZURE_OPENAI_API_KEY"],
                    max_retries=5)
    model = os.environ["AZURE_OPENAI_IMAGE_DEPLOYMENT"]
    v2 = list(csv.DictReader(open(root / "data/test_set/answer_key.csv")))
    out_dir = root / "data/pilot_v3b"
    (out_dir / "set_1").mkdir(parents=True, exist_ok=True)
    recipes = {  # level: (AI view prompt, code effects applied after it)
        "mild": (AI_VIEWS["ai_angle_15"], lambda im: motion_blur(im, 0.006)),
        "hard": (AI_VIEWS["ai_angle_30"], lambda im: defocus(motion_blur(zoom(im, 0.75), 0.012), 0.004)),
    }
    rows, jobs = [], []

    def add(source, verdict, edit, im, prompt="", usage=None):
        photo = f"set_1/{secrets.token_hex(4)}.jpg"
        im.save(out_dir / photo, "JPEG", quality=90)
        rows.append(dict(photo=photo, set=1, report_photo=source, item_id="", expected_verdict=verdict, edit=edit,
                         source=source, prompt=prompt, model=model if usage else "v2", checked="", notes="",
                         input_tokens=getattr(usage, "input_tokens", ""), output_tokens=getattr(usage, "output_tokens", "")))

    with ThreadPoolExecutor(4) as pool:
        for name in PHOTOS:
            source = f"data/old_photos/meridian_2018/{name}"
            for verdict in bases:
                base_row = next(r for r in v2 if r["source"] == source and r["edit"] == verdict)
                base = Image.open(root / "data/test_set" / base_row["photo"]).convert("RGB")
                add(source, verdict, f"{verdict}_0_v2", base, base_row["prompt"])
                for level, (prompt, effects) in recipes.items():
                    jobs.append((source, verdict, level, prompt, effects, pool.submit(ai_view, client, model, base, prompt)))
        for source, verdict, level, prompt, effects, job in jobs:
            try:
                im, usage = job.result()
            except Exception as e:
                print("FAILED", source, verdict, level, e)
                continue
            add(source, verdict, f"{verdict}_{level}", effects(im), prompt, usage)
            print("made", source.split("/")[-1], verdict, level, usage.input_tokens, usage.output_tokens)

    with open(out_dir / "answer_key.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "pilot photos in", out_dir)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] == "conditions":
        main_conditions(Path(sys.argv[1]).resolve())
    else:
        main(Path(sys.argv[1]).resolve())
