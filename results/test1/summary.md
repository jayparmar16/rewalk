# Test 1 results (2026-11-30)

Rules: plan.md, "Test 1 rules (fixed before running, 2026-11-30)". Made by `scripts/test1.py`. The new photos are AI-edited copies of the report photos, which are likely easier to match than field photos.

- Gallery: 453 report photos from the Meridian PDF, in 227 near-duplicate groups (largest 4).
- Calibration: 84 set_1 photos (aligned, mild, hard) + 20 negatives (`negatives.txt`).
- Scored: 162 photos (set_2 and set_3 of aligned, mild, hard; 6 decoys). Dates are ignored.
- "top-1" and "top-5" are over the real photos only (a decoy has no right answer); "with cutoff" is over all photos, decoys included, and is the share of right picks.

## Cutoffs (set on the calibration photos)

| embedder (first choice, cosine of the top 1) | cutoff |
|---|---|
| clip | 0.7796 |
| dinov2 | 0.6503 |
| megaloc | 0.1889 |

LightGlue (on megaloc's top 5, inliers after RANSAC): 21.0

## Step 1: embedders (scored photos)

### By level

| group | embedder | photos | top-1 | top-5 | right with cutoff |
|---|---|---|---|---|---|
| aligned | clip | 54 | 50/52 (96.2%) | 51/52 (98.1%) | 43/54 (79.6%) |
| aligned | dinov2 | 54 | 48/52 (92.3%) | 52/52 (100.0%) | 44/54 (81.5%) |
| aligned | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 54/54 (100.0%) |
| mild | clip | 54 | 43/52 (82.7%) | 48/52 (92.3%) | 37/54 (68.5%) |
| mild | dinov2 | 54 | 49/52 (94.2%) | 51/52 (98.1%) | 45/54 (83.3%) |
| mild | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 53/54 (98.1%) |
| hard | clip | 54 | 34/52 (65.4%) | 47/52 (90.4%) | 32/54 (59.3%) |
| hard | dinov2 | 54 | 46/52 (88.5%) | 50/52 (96.2%) | 41/54 (75.9%) |
| hard | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 52/54 (96.3%) |
| mild+hard | clip | 108 | 77/104 (74.0%) | 95/104 (91.3%) | 69/108 (63.9%) |
| mild+hard | dinov2 | 108 | 95/104 (91.3%) | 101/104 (97.1%) | 86/108 (79.6%) |
| mild+hard | megaloc | 108 | 104/104 (100.0%) | 104/104 (100.0%) | 105/108 (97.2%) |
| all scored | clip | 162 | 127/156 (81.4%) | 146/156 (93.6%) | 112/162 (69.1%) |
| all scored | dinov2 | 162 | 143/156 (91.7%) | 153/156 (98.1%) | 130/162 (80.2%) |
| all scored | megaloc | 162 | 156/156 (100.0%) | 156/156 (100.0%) | 159/162 (98.1%) |

### By edit type, scored mild+hard

| group | embedder | photos | top-1 | top-5 | right with cutoff |
|---|---|---|---|---|---|
| same | clip | 34 | 27/34 (79.4%) | 34/34 (100.0%) | 26/34 (76.5%) |
| same | dinov2 | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 32/34 (94.1%) |
| same | megaloc | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 34/34 (100.0%) |
| worse | clip | 36 | 26/36 (72.2%) | 31/36 (86.1%) | 20/36 (55.6%) |
| worse | dinov2 | 36 | 31/36 (86.1%) | 34/36 (94.4%) | 23/36 (63.9%) |
| worse | megaloc | 36 | 36/36 (100.0%) | 36/36 (100.0%) | 34/36 (94.4%) |
| repaired | clip | 34 | 24/34 (70.6%) | 30/34 (88.2%) | 22/34 (64.7%) |
| repaired | dinov2 | 34 | 30/34 (88.2%) | 33/34 (97.1%) | 27/34 (79.4%) |
| repaired | megaloc | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 33/34 (97.1%) |
| decoy | clip | 4 | - | - | 1/4 (25.0%) |
| decoy | dinov2 | 4 | - | - | 4/4 (100.0%) |
| decoy | megaloc | 4 | - | - | 4/4 (100.0%) |

### By edit type, all scored

| group | embedder | photos | top-1 | top-5 | right with cutoff |
|---|---|---|---|---|---|
| same | clip | 51 | 44/51 (86.3%) | 51/51 (100.0%) | 43/51 (84.3%) |
| same | dinov2 | 51 | 51/51 (100.0%) | 51/51 (100.0%) | 49/51 (96.1%) |
| same | megaloc | 51 | 51/51 (100.0%) | 51/51 (100.0%) | 51/51 (100.0%) |
| worse | clip | 54 | 43/54 (79.6%) | 48/54 (88.9%) | 32/54 (59.3%) |
| worse | dinov2 | 54 | 48/54 (88.9%) | 52/54 (96.3%) | 35/54 (64.8%) |
| worse | megaloc | 54 | 54/54 (100.0%) | 54/54 (100.0%) | 52/54 (96.3%) |
| repaired | clip | 51 | 40/51 (78.4%) | 47/51 (92.2%) | 36/51 (70.6%) |
| repaired | dinov2 | 51 | 44/51 (86.3%) | 50/51 (98.0%) | 40/51 (78.4%) |
| repaired | megaloc | 51 | 51/51 (100.0%) | 51/51 (100.0%) | 50/51 (98.0%) |
| decoy | clip | 6 | - | - | 1/6 (16.7%) |
| decoy | dinov2 | 6 | - | - | 6/6 (100.0%) |
| decoy | megaloc | 6 | - | - | 6/6 (100.0%) |

**Best embedder: megaloc** (highest top-5 on scored mild+hard real photos, clip 95/104, dinov2 101/104, megaloc 104/104; ties go to top-1).

## Step 2: pickers on megaloc's top 5 (right picks, decoys included)

### By level

| group | photos | first | lightglue | vlm |
|---|---|---|---|---|
| aligned | 54 | 54/54 (100.0%) | 50/54 (92.6%) | 52/54 (96.3%) |
| mild | 54 | 53/54 (98.1%) | 44/54 (81.5%) | 54/54 (100.0%) |
| hard | 54 | 52/54 (96.3%) | 39/54 (72.2%) | 50/54 (92.6%) |
| mild+hard | 108 | 105/108 (97.2%) | 83/108 (76.9%) | 104/108 (96.3%) |
| all scored | 162 | 159/162 (98.1%) | 133/162 (82.1%) | 156/162 (96.3%) |

### By edit type, scored mild+hard

| group | photos | first | lightglue | vlm |
|---|---|---|---|---|
| same | 34 | 34/34 (100.0%) | 28/34 (82.4%) | 34/34 (100.0%) |
| worse | 36 | 34/36 (94.4%) | 25/36 (69.4%) | 35/36 (97.2%) |
| repaired | 34 | 33/34 (97.1%) | 26/34 (76.5%) | 32/34 (94.1%) |
| decoy | 4 | 4/4 (100.0%) | 4/4 (100.0%) | 3/4 (75.0%) |

### By edit type, all scored

| group | photos | first | lightglue | vlm |
|---|---|---|---|---|
| same | 51 | 51/51 (100.0%) | 43/51 (84.3%) | 51/51 (100.0%) |
| worse | 54 | 52/54 (96.3%) | 42/54 (77.8%) | 53/54 (98.1%) |
| repaired | 51 | 50/51 (98.0%) | 42/51 (82.4%) | 48/51 (94.1%) |
| decoy | 6 | 6/6 (100.0%) | 6/6 (100.0%) | 4/6 (66.7%) |

## Pass rule (scored mild+hard)

first choice 97.2% (passes), LightGlue 76.9% (fails), VLM 96.3%; threshold for a free option: at least 90% and at least 91.3% (VLM minus 5 points). Winner: first choice.

## VLM cost

162 calls, 258073 input tokens, 87673 output tokens, 940 s in all (5.8 s per call).

## Photos all three pickers get wrong (0)

