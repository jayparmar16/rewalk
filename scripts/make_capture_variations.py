#!/usr/bin/env python3
"""Make test set v3: realistic re-shoots of every v2 photo, at two levels.

  mild: camera turned ~15 degrees (AI), then light motion blur (code)
  hard: camera turned ~30 degrees (AI), then zoom to 75% of the view and gentle blur (code)

Each v2 photo in data/test_set/ (same, worse, repaired and the decoys) gets one image per level.
Output in data/test_set_v3/:
  mild/set_N/, hard/set_N/  test images; set_N matches the v2 set, so each set has one image per report photo
  raw/                      the AI result before blur and zoom, for re-tuning the code effects for free
  answer_key.csv            v2's columns plus level, base_photo and token counts

Rerunning skips images already made.
    .venv/bin/python -I scripts/make_capture_variations.py <project_root>
"""
import base64
import csv
import io
import os
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import cv2
import numpy as np
from openai import OpenAI
from PIL import ExifTags, Image, ImageFilter, ImageOps

STAMP_DATE = "2026:11:14 12:00:00"  # same as v2: after the report date
KEEP = ("This is the same real place. Keep every building element and material, and every crack, stain "
        "and defect, exactly as it is; only the camera moves. It must look like an ordinary phone photo. "
        "Do not add people, text or license plates.")
TURN = {
    "mild": "Show this scene photographed by someone standing about 1.5 metres to the {side} of the "
            "original camera, turned about 15 degrees so they still face the same spot.",
    "hard": "Show this scene photographed by someone standing about 3 metres to the {side} of the "
            "original camera, turned about 30 degrees so they still face the same spot.",
}
FIELDS = ["photo", "level", "set", "report_photo", "also_matches", "item_id", "expected_verdict", "edit", "source",
          "base_photo", "raw_photo", "prompt", "model", "input_tokens", "output_tokens", "made_at", "checked", "notes"]


def load_env(path):
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def turn_camera(client, model, im, prompt):
    """AI pass at low input fidelity, so the camera can actually move."""
    buf = io.BytesIO()
    im.save(buf, "PNG")
    resp = client.images.edit(model=model, image=("photo.png", buf.getvalue(), "image/png"),
                              prompt=f"{prompt} {KEEP}", size="1536x1024", quality="medium", input_fidelity="low")
    out = Image.open(io.BytesIO(base64.b64decode(resp.data[0].b64_json))).convert("RGB")
    return ImageOps.fit(out, (round(out.height * im.width / im.height), out.height)), resp.usage


def zoom(im, overlap, dx):
    """Keep `overlap` of the frame, off-centre by dx, and scale back up."""
    w, h = im.size
    cw, ch = int(w * overlap), int(h * overlap)
    x0, y0 = int((w - cw) * (0.5 + dx)), int((h - ch) * 0.55)
    return im.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.LANCZOS)


def motion_blur(im, length_frac, angle=20):
    n = max(3, int(im.width * length_frac))
    kernel = np.zeros((n, n), np.float32)
    kernel[n // 2, :] = 1
    kernel = cv2.warpAffine(kernel, cv2.getRotationMatrix2D((n / 2 - 0.5, n / 2 - 0.5), angle, 1), (n, n))
    return Image.fromarray(cv2.filter2D(np.asarray(im), -1, kernel / kernel.sum()))


def defocus(im, radius_frac):
    return im.filter(ImageFilter.GaussianBlur(max(1, im.width * radius_frac)))


def camera_effects(im, level, side):
    if level == "mild":
        return motion_blur(im, 0.006)
    return defocus(motion_blur(zoom(im, 0.75, dx=0.1 if side == "left" else -0.1), 0.008), 0.0025)


def save(im, path, software):
    exif = Image.Exif()
    exif[ExifTags.Base.ImageDescription] = "AI-edited image, not a real photo"
    exif[ExifTags.Base.Software] = software
    exif[ExifTags.Base.DateTime] = STAMP_DATE
    sub = exif.get_ifd(ExifTags.IFD.Exif)
    sub[ExifTags.Base.DateTimeOriginal] = STAMP_DATE
    sub[ExifTags.Base.DateTimeDigitized] = STAMP_DATE
    im.save(path, "JPEG", quality=92, exif=exif)


def main(root):
    load_env(root / ".env")
    url = urlsplit(os.environ["AZURE_OPENAI_ENDPOINT"])
    client = OpenAI(base_url=f"{url.scheme}://{url.netloc}/openai/v1/", api_key=os.environ["AZURE_OPENAI_API_KEY"],
                    max_retries=5)
    model = os.environ["AZURE_OPENAI_IMAGE_DEPLOYMENT"]
    v2_dir, out_dir = root / "data/test_set", root / "data/test_set_v3"
    key_path = out_dir / "answer_key.csv"
    out_dir.mkdir(parents=True, exist_ok=True)

    v2 = list(csv.DictReader(open(v2_dir / "answer_key.csv")))
    done = {(r["base_photo"], r["level"]) for r in csv.DictReader(open(key_path))} if key_path.exists() else set()
    todo = []
    for i, row in enumerate(sorted(v2, key=lambda r: r["photo"])):
        side = "left" if i % 2 else "right"  # alternate so not every re-shoot turns the same way
        for level in TURN:
            if (row["photo"], level) not in done:
                todo.append((row, level, side, TURN[level].format(side=side)))
    print(f"{len(done)} already made, {len(todo)} to make with {model}")

    (out_dir / "README.txt").write_text(
        "Every image here is AI-edited (camera moved by AI, blur and zoom by code). Some show made-up damage or\n"
        "repairs on a real school. Label them 'AI-edited' wherever they are shared. Answers: answer_key.csv.\n")
    new_key = not key_path.exists()
    with open(key_path, "a", newline="") as f, ThreadPoolExecutor(4) as pool:
        writer = csv.DictWriter(f, FIELDS)
        if new_key:
            writer.writeheader()
        jobs = {pool.submit(turn_camera, client, model, Image.open(v2_dir / row["photo"]).convert("RGB"), prompt):
                (row, level, side, prompt) for row, level, side, prompt in todo}
        for n, job in enumerate(as_completed(jobs), 1):
            row, level, side, prompt = jobs[job]
            try:
                raw, usage = job.result()
            except Exception as e:
                print(f"[{n}/{len(todo)}] FAILED {row['photo']} {level}: {e}")
                continue
            name = f"{secrets.token_hex(4)}.jpg"
            photo, raw_photo = f"{level}/set_{row['set']}/{name}", f"raw/{name}"
            for p in (photo, raw_photo):
                (out_dir / p).parent.mkdir(parents=True, exist_ok=True)
            software = f"Re-Walk test set v3 (azure:{model})"
            save(raw, out_dir / raw_photo, software)
            save(camera_effects(raw, level, side), out_dir / photo, software)
            writer.writerow(dict(
                photo=photo, level=level, set=row["set"], report_photo=row["report_photo"],
                also_matches=row["also_matches"], item_id=row["item_id"], expected_verdict=row["expected_verdict"],
                edit=f"{row['edit']}_{level}", source=row["source"], base_photo=row["photo"], raw_photo=raw_photo,
                prompt=prompt, model=f"azure:{model}", input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens, made_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                checked="", notes=""))
            f.flush()
            print(f"[{n}/{len(todo)}] {row['source'].split('/')[-1]:18} {row['edit']:8} {level:4} -> {photo}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
