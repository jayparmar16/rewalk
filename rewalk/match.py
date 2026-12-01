"""Match new photos to report photos, all locally.

1. An embedding model turns every photo into a vector; cosine similarity gives each new photo its top 5 report photos.
2. A picker makes the final choice: `first` (the top 1), `lightglue` (most matched points) or `vlm`.
3. If several new photos match one report photo, the newest wins.
Models load one at a time and are freed when done.
"""
import gc

import cv2
import numpy as np
import torch

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
TOP_K = 5
# "no match" cutoffs, set by Test 1 (2026-11-30) on set_1 of all three levels + 20 negatives (see results/test1/summary.md)
CUTOFF = {
    "first": {"clip": 0.7796, "dinov2": 0.6503, "megaloc": 0.2011},  # cosine similarity of the top 1
    "lightglue": 21.0,                                               # matched points that survive RANSAC (on megaloc's top 5)
}


def free():
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


# --- embedding models: each takes a list of PIL images, returns an (N, D) array of unit vectors ---

def _embed(load, images, batch=16):
    prep, model = load()
    out = []
    with torch.no_grad():
        for i in range(0, len(images), batch):
            v = model(prep(images[i:i + batch]).to(DEVICE))
            out.append(torch.nn.functional.normalize(v.float(), dim=-1).cpu())
    del prep, model
    free()
    return torch.cat(out).numpy()


def _clip():
    from transformers import CLIPModel, CLIPProcessor
    name = "openai/clip-vit-large-patch14"
    model, proc = CLIPModel.from_pretrained(name).to(DEVICE).eval(), CLIPProcessor.from_pretrained(name)

    def features(x):
        out = model.get_image_features(pixel_values=x)
        return out if torch.is_tensor(out) else out.pooler_output
    return (lambda ims: proc(images=ims, return_tensors="pt")["pixel_values"]), features


def _dinov2():
    from transformers import AutoImageProcessor, AutoModel
    name = "facebook/dinov2-base"
    model, proc = AutoModel.from_pretrained(name).to(DEVICE).eval(), AutoImageProcessor.from_pretrained(name)
    return (lambda ims: proc(images=ims, return_tensors="pt")["pixel_values"]), lambda x: model(pixel_values=x).pooler_output


def _siglip2():
    from transformers import AutoModel, AutoProcessor
    name = "google/siglip2-so400m-patch14-384"
    model, proc = AutoModel.from_pretrained(name).to(DEVICE).eval(), AutoProcessor.from_pretrained(name)

    def features(x):
        out = model.get_image_features(pixel_values=x)
        return out if torch.is_tensor(out) else out.pooler_output
    return (lambda ims: proc(images=ims, return_tensors="pt")["pixel_values"]), features


def _megaloc():
    from torchvision import transforms as T
    model = torch.hub.load("gmberton/MegaLoc", "get_trained_model", trust_repo=True).to(DEVICE).eval()
    tf = T.Compose([T.Resize((322, 322)), T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
    return (lambda ims: torch.stack([tf(im) for im in ims])), model


EMBEDDERS = {
    "clip": lambda images: _embed(_clip, images),
    "dinov2": lambda images: _embed(_dinov2, images),
    "megaloc": lambda images: _embed(_megaloc, images),
    "siglip2": lambda images: _embed(_siglip2, images),  # no entry in CUTOFF yet: Test 1b reports its cutoffs
}


# --- pickers ---

def lightglue_inliers(pairs):
    """For (image_a, image_b) pairs, the number of LightGlue (DISK) matches that survive RANSAC."""
    from lightglue import DISK, LightGlue
    from lightglue.utils import numpy_image_to_torch, rbd
    extractor = DISK(max_num_keypoints=2048).eval().to(DEVICE)
    matcher = LightGlue(features="disk").eval().to(DEVICE)
    cache = {}  # features of each image, computed once

    def feats(im):
        if id(im) not in cache:
            small = im.copy()
            small.thumbnail((1024, 1024))
            cache[id(im)] = extractor.extract(numpy_image_to_torch(np.asarray(small)).to(DEVICE))
        return cache[id(im)]
    counts = []
    with torch.no_grad():
        for a, b in pairs:
            fa, fb = feats(a), feats(b)
            m = rbd(matcher({"image0": fa, "image1": fb}))["matches"]
            n = 0
            if len(m) >= 8:
                p0 = rbd(fa)["keypoints"][m[:, 0]].cpu().numpy()
                p1 = rbd(fb)["keypoints"][m[:, 1]].cpu().numpy()
                try:
                    _, mask = cv2.findFundamentalMat(p0, p1, cv2.USAC_MAGSAC, 1.0, 0.999, 10000)
                except cv2.error:  # degenerate matches (e.g. all on one line): no model, so no inliers
                    mask = None
                n = int(mask.sum()) if mask is not None else 0
            counts.append(n)
    del extractor, matcher, cache
    free()
    return counts


VLM_SCHEMA = {
    "type": "object",
    "properties": {"choice": {"type": "integer", "enum": list(range(TOP_K + 1))}},
    "required": ["choice"],
    "additionalProperties": False,
}
VLM_PROMPT = """Image 1 is a new photo of a building. Images 2 to {n} are candidate photos from an older report, \
numbered 1 to {k}. Which candidate shows the same building element in the same place as image 1? \
The item may have changed (damage, repair) and the camera may have moved a little. \
Answer with the candidate's number, or 0 if none of them shows it."""


def match(report_images, new_images, embed, picker="first", ask=None, embedder_name="megaloc", cutoff=None):
    """Returns one dict per new image: {report: index into report_images or None, score: float, top: [indexes], top_scores: [cosine similarity of each]}."""
    vecs = embed(list(report_images) + list(new_images))  # report photos are embedded once, here
    sims = vecs[len(report_images):] @ vecs[:len(report_images)].T
    top = np.argsort(-sims, axis=1)[:, :TOP_K]
    if picker == "first":
        cutoff = CUTOFF["first"][embedder_name] if cutoff is None else cutoff
        picks = [(int(t[0]), float(sims[i, t[0]])) for i, t in enumerate(top)]
        picks = [(j, s) if s >= cutoff else (None, s) for j, s in picks]
    elif picker == "lightglue":
        cutoff = CUTOFF["lightglue"] if cutoff is None else cutoff
        counts = lightglue_inliers([(new_images[i], report_images[j]) for i, t in enumerate(top) for j in t])
        picks = []
        for i, t in enumerate(top):
            n = counts[i * len(t):(i + 1) * len(t)]
            best = int(np.argmax(n))
            picks.append((int(t[best]) if n[best] >= cutoff else None, float(n[best])))
    elif picker == "vlm":
        picks = []
        for i, t in enumerate(top):  # ponytail: no no-match cutoff here, the VLM says 0 itself
            answer = ask(VLM_PROMPT.format(n=len(t) + 1, k=len(t)), [new_images[i]] + [report_images[j] for j in t], VLM_SCHEMA)
            c = answer["choice"]
            picks.append((int(t[c - 1]), float(sims[i, t[c - 1]])) if 1 <= c <= len(t) else (None, float(sims[i, t[0]])))
    else:
        raise ValueError(f"unknown picker {picker!r}")
    return [{"report": j, "score": s, "top": [int(x) for x in t], "top_scores": [float(sims[i, x]) for x in t]}
            for i, ((j, s), t) in enumerate(zip(picks, top))]


def newest_wins(matches):
    """matches: dicts with `report`, `date` (ISO text), `score`. Returns (winners by report, losers).
    The newest date wins; the same date goes to the higher score."""
    winners, losers = {}, []
    for m in sorted(matches, key=lambda m: (m["date"], m["score"]), reverse=True):
        if m["report"] in winners:
            losers.append(m)
        else:
            winners[m["report"]] = m
    return winners, losers
