# Test 1b results

Rules: plan.md, "Test 1b rules (fixed before running, 2026-11-30)". Made by `scripts/test1b.py`. The new photos are AI-edited copies of the report photos, which are likely easier to match than field photos. Test 1 (`results/test1`) is unchanged.

- Galleries: **Meridian** = 225 report photos (new reader). **Meridian + distractors** = 926 photos (701 distractors from 8 other PDFs; 21 more were removed because they are the same picture as one of the 20 negatives; `distractors.txt`). The distractor gallery decides.
- Calibration: 84 set_1 photos + 20 negatives. Scored: 162 photos (set_2 and set_3 of aligned, mild, hard; 6 decoys; 108 are mild+hard). Dates are ignored.
- "top-1" and "top-5" are over the real photos only; "with cutoff" is over all photos, decoys included. A distractor is always a wrong answer.
- Intervals are 95% bootstrap intervals over scenes (the 26 report items; each decoy is its own unit), 2000 draws, seed 0. They are wide: the 156 real photos are 26 scenes.

## Cutoffs (set on the calibration photos; cosine of the top 1)

| embedder | Meridian | Meridian + distractors |
|---|---|---|
| clip | 0.8113 | 0.7247 |
| dinov2 | 0.5858 | 0.7158 |
| megaloc | 0.1889 | 0.2801 |
| siglip2 | 0.7448 | 0.7357 |

LightGlue (on megaloc's top 5 in the distractor gallery, inliers after RANSAC): 22.0

## Step 1: embedders (scored photos)

### Meridian, by level

| group | embedder | photos | top-1 | top-5 | right with cutoff |
|---|---|---|---|---|---|
| aligned | clip | 54 | 48/52 (92.3%) | 51/52 (98.1%) | 41/54 (75.9%) |
| aligned | dinov2 | 54 | 49/52 (94.2%) | 52/52 (100.0%) | 48/54 (88.9%) |
| aligned | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 54/54 (100.0%) |
| aligned | siglip2 | 54 | 47/52 (90.4%) | 52/52 (100.0%) | 43/54 (79.6%) |
| mild | clip | 54 | 43/52 (82.7%) | 50/52 (96.2%) | 36/54 (66.7%) |
| mild | dinov2 | 54 | 48/52 (92.3%) | 52/52 (100.0%) | 48/54 (88.9%) |
| mild | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 53/54 (98.1%) |
| mild | siglip2 | 54 | 48/52 (92.3%) | 52/52 (100.0%) | 45/54 (83.3%) |
| hard | clip | 54 | 33/52 (63.5%) | 46/52 (88.5%) | 26/54 (48.1%) |
| hard | dinov2 | 54 | 45/52 (86.5%) | 51/52 (98.1%) | 43/54 (79.6%) |
| hard | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 52/54 (96.3%) |
| hard | siglip2 | 54 | 41/52 (78.8%) | 51/52 (98.1%) | 39/54 (72.2%) |
| mild+hard | clip | 108 | 76/104 (73.1%) | 96/104 (92.3%) | 62/108 (57.4%) |
| mild+hard | dinov2 | 108 | 93/104 (89.4%) | 103/104 (99.0%) | 91/108 (84.3%) |
| mild+hard | megaloc | 108 | 104/104 (100.0%) | 104/104 (100.0%) | 105/108 (97.2%) |
| mild+hard | siglip2 | 108 | 89/104 (85.6%) | 103/104 (99.0%) | 84/108 (77.8%) |
| all scored | clip | 162 | 124/156 (79.5%) | 147/156 (94.2%) | 103/162 (63.6%) |
| all scored | dinov2 | 162 | 142/156 (91.0%) | 155/156 (99.4%) | 139/162 (85.8%) |
| all scored | megaloc | 162 | 156/156 (100.0%) | 156/156 (100.0%) | 159/162 (98.1%) |
| all scored | siglip2 | 162 | 136/156 (87.2%) | 155/156 (99.4%) | 127/162 (78.4%) |

### Meridian, by edit type, mild+hard

| group | embedder | photos | top-1 | top-5 | right with cutoff |
|---|---|---|---|---|---|
| same | clip | 34 | 26/34 (76.5%) | 32/34 (94.1%) | 25/34 (73.5%) |
| same | dinov2 | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 34/34 (100.0%) |
| same | megaloc | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 34/34 (100.0%) |
| same | siglip2 | 34 | 31/34 (91.2%) | 34/34 (100.0%) | 31/34 (91.2%) |
| worse | clip | 36 | 26/36 (72.2%) | 32/36 (88.9%) | 14/36 (38.9%) |
| worse | dinov2 | 36 | 30/36 (83.3%) | 36/36 (100.0%) | 26/36 (72.2%) |
| worse | megaloc | 36 | 36/36 (100.0%) | 36/36 (100.0%) | 34/36 (94.4%) |
| worse | siglip2 | 36 | 28/36 (77.8%) | 35/36 (97.2%) | 23/36 (63.9%) |
| repaired | clip | 34 | 24/34 (70.6%) | 32/34 (94.1%) | 20/34 (58.8%) |
| repaired | dinov2 | 34 | 29/34 (85.3%) | 33/34 (97.1%) | 27/34 (79.4%) |
| repaired | megaloc | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 33/34 (97.1%) |
| repaired | siglip2 | 34 | 30/34 (88.2%) | 34/34 (100.0%) | 28/34 (82.4%) |
| decoy | clip | 4 | - | - | 3/4 (75.0%) |
| decoy | dinov2 | 4 | - | - | 4/4 (100.0%) |
| decoy | megaloc | 4 | - | - | 4/4 (100.0%) |
| decoy | siglip2 | 4 | - | - | 2/4 (50.0%) |

### Meridian, scored mild+hard, 95% intervals (%)

| embedder | top-1 | top-5 |
|---|---|---|
| clip | 59.6 to 85.6 | 82.7 to 99.0 |
| dinov2 | 80.8 to 96.2 | 97.1 to 100.0 |
| megaloc | 100.0 to 100.0 | 100.0 to 100.0 |
| siglip2 | 75.0 to 94.2 | 97.1 to 100.0 |

### Meridian + distractors, by level

| group | embedder | photos | top-1 | top-5 | right with cutoff |
|---|---|---|---|---|---|
| aligned | clip | 54 | 46/52 (88.5%) | 50/52 (96.2%) | 44/54 (81.5%) |
| aligned | dinov2 | 54 | 48/52 (92.3%) | 51/52 (98.1%) | 42/54 (77.8%) |
| aligned | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 53/54 (98.1%) |
| aligned | siglip2 | 54 | 43/52 (82.7%) | 51/52 (98.1%) | 42/54 (77.8%) |
| mild | clip | 54 | 40/52 (76.9%) | 48/52 (92.3%) | 40/54 (74.1%) |
| mild | dinov2 | 54 | 46/52 (88.5%) | 51/52 (98.1%) | 39/54 (72.2%) |
| mild | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 52/54 (96.3%) |
| mild | siglip2 | 54 | 44/52 (84.6%) | 51/52 (98.1%) | 43/54 (79.6%) |
| hard | clip | 54 | 27/52 (51.9%) | 44/52 (84.6%) | 26/54 (48.1%) |
| hard | dinov2 | 54 | 41/52 (78.8%) | 50/52 (96.2%) | 26/54 (48.1%) |
| hard | megaloc | 54 | 52/52 (100.0%) | 52/52 (100.0%) | 45/54 (83.3%) |
| hard | siglip2 | 54 | 40/52 (76.9%) | 49/52 (94.2%) | 39/54 (72.2%) |
| mild+hard | clip | 108 | 67/104 (64.4%) | 92/104 (88.5%) | 66/108 (61.1%) |
| mild+hard | dinov2 | 108 | 87/104 (83.7%) | 101/104 (97.1%) | 65/108 (60.2%) |
| mild+hard | megaloc | 108 | 104/104 (100.0%) | 104/104 (100.0%) | 97/108 (89.8%) |
| mild+hard | siglip2 | 108 | 84/104 (80.8%) | 100/104 (96.2%) | 82/108 (75.9%) |
| all scored | clip | 162 | 113/156 (72.4%) | 142/156 (91.0%) | 110/162 (67.9%) |
| all scored | dinov2 | 162 | 135/156 (86.5%) | 152/156 (97.4%) | 107/162 (66.0%) |
| all scored | megaloc | 162 | 156/156 (100.0%) | 156/156 (100.0%) | 150/162 (92.6%) |
| all scored | siglip2 | 162 | 127/156 (81.4%) | 151/156 (96.8%) | 124/162 (76.5%) |

### Meridian + distractors, by edit type, mild+hard

| group | embedder | photos | top-1 | top-5 | right with cutoff |
|---|---|---|---|---|---|
| same | clip | 34 | 25/34 (73.5%) | 32/34 (94.1%) | 25/34 (73.5%) |
| same | dinov2 | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 26/34 (76.5%) |
| same | megaloc | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 33/34 (97.1%) |
| same | siglip2 | 34 | 31/34 (91.2%) | 34/34 (100.0%) | 31/34 (91.2%) |
| worse | clip | 36 | 21/36 (58.3%) | 29/36 (80.6%) | 21/36 (58.3%) |
| worse | dinov2 | 36 | 27/36 (75.0%) | 34/36 (94.4%) | 13/36 (36.1%) |
| worse | megaloc | 36 | 36/36 (100.0%) | 36/36 (100.0%) | 31/36 (86.1%) |
| worse | siglip2 | 36 | 26/36 (72.2%) | 34/36 (94.4%) | 23/36 (63.9%) |
| repaired | clip | 34 | 21/34 (61.8%) | 31/34 (91.2%) | 20/34 (58.8%) |
| repaired | dinov2 | 34 | 26/34 (76.5%) | 33/34 (97.1%) | 22/34 (64.7%) |
| repaired | megaloc | 34 | 34/34 (100.0%) | 34/34 (100.0%) | 29/34 (85.3%) |
| repaired | siglip2 | 34 | 27/34 (79.4%) | 32/34 (94.1%) | 27/34 (79.4%) |
| decoy | clip | 4 | - | - | 0/4 (0.0%) |
| decoy | dinov2 | 4 | - | - | 4/4 (100.0%) |
| decoy | megaloc | 4 | - | - | 4/4 (100.0%) |
| decoy | siglip2 | 4 | - | - | 1/4 (25.0%) |

### Meridian + distractors, scored mild+hard, 95% intervals (%)

| embedder | top-1 | top-5 |
|---|---|---|
| clip | 51.0 to 76.9 | 76.9 to 98.1 |
| dinov2 | 73.1 to 92.3 | 92.3 to 100.0 |
| megaloc | 100.0 to 100.0 | 100.0 to 100.0 |
| siglip2 | 68.3 to 91.3 | 90.4 to 100.0 |

### No-match AUROC (top-1 cosine; positives are real photos whose top 1 is right, negatives are decoys and the 20 negatives)

"All 266" includes the calibration photos, which also set the cutoffs; the other two columns split them.

| embedder | gallery | all 266 | scored only (162) | calibration only (104) |
|---|---|---|---|---|
| clip | Meridian | 0.840 | 0.813 | 0.848 |
| clip | Meridian + distractors | 0.589 | 0.696 | 0.545 |
| dinov2 | Meridian | 0.964 | 0.977 | 0.946 |
| dinov2 | Meridian + distractors | 0.916 | 0.916 | 0.924 |
| megaloc | Meridian | 1.000 | 1.000 | 1.000 |
| megaloc | Meridian + distractors | 0.984 | 0.993 | 0.992 |
| siglip2 | Meridian | 0.790 | 0.902 | 0.773 |
| siglip2 | Meridian + distractors | 0.453 | 0.773 | 0.373 |

**Best embedder: megaloc** (highest top-5 on scored mild+hard real photos in the distractor gallery: clip 92/104, dinov2 101/104, megaloc 104/104, siglip2 100/104; ties go to top-1, then AUROC).

## Step 2: pickers on megaloc's top 5, distractor gallery (right picks, decoys included)

### by level

| group | photos | first choice | LightGlue | Luna (gpt-6-luna) | Qwen3.5 4B |
|---|---|---|---|---|---|
| aligned | 54 | 53/54 (98.1%) | 50/54 (92.6%) | 51/54 (94.4%) | 0/54 (0.0%) |
| mild | 54 | 52/54 (96.3%) | 39/54 (72.2%) | 53/54 (98.1%) | 0/54 (0.0%) |
| hard | 54 | 45/54 (83.3%) | 32/54 (59.3%) | 49/54 (90.7%) | 0/54 (0.0%) |
| mild+hard | 108 | 97/108 (89.8%) | 71/108 (65.7%) | 102/108 (94.4%) | 0/108 (0.0%) |
| all scored | 162 | 150/162 (92.6%) | 121/162 (74.7%) | 153/162 (94.4%) | 0/162 (0.0%) |

### by edit type, mild+hard

| group | photos | first choice | LightGlue | Luna (gpt-6-luna) | Qwen3.5 4B |
|---|---|---|---|---|---|
| same | 34 | 33/34 (97.1%) | 25/34 (73.5%) | 34/34 (100.0%) | 0/34 (0.0%) |
| worse | 36 | 31/36 (86.1%) | 18/36 (50.0%) | 34/36 (94.4%) | 0/36 (0.0%) |
| repaired | 34 | 29/34 (85.3%) | 24/34 (70.6%) | 32/34 (94.1%) | 0/34 (0.0%) |
| decoy | 4 | 4/4 (100.0%) | 4/4 (100.0%) | 2/4 (50.0%) | 0/4 (0.0%) |

### by edit type, all scored

| group | photos | first choice | LightGlue | Luna (gpt-6-luna) | Qwen3.5 4B |
|---|---|---|---|---|---|
| same | 51 | 50/51 (98.0%) | 40/51 (78.4%) | 51/51 (100.0%) | 0/51 (0.0%) |
| worse | 54 | 48/54 (88.9%) | 35/54 (64.8%) | 52/54 (96.3%) | 0/54 (0.0%) |
| repaired | 51 | 46/51 (90.2%) | 40/51 (78.4%) | 48/51 (94.1%) | 0/51 (0.0%) |
| decoy | 6 | 6/6 (100.0%) | 6/6 (100.0%) | 2/6 (33.3%) | 0/6 (0.0%) |

### Scored mild+hard, 95% intervals (%)

| picker | right | interval |
|---|---|---|
| first choice | 97/108 (89.8%) | 80.2 to 97.1 |
| LightGlue | 71/108 (65.7%) | 54.1 to 76.6 |
| Luna (gpt-6-luna) | 102/108 (94.4%) | 89.2 to 98.3 |
| Qwen3.5 4B | 0/108 (0.0%) | 0.0 to 0.0 |

## Pass rule (scored mild+hard, distractor gallery)

first choice 89.8% (fails), LightGlue 65.7% (fails), Luna 94.4%; threshold for a free option: at least 90% and at least 89.4% (Luna minus 5 points). Winner: Luna (gpt-6-luna) (no free option passes, so Luna is what is left).

Qwen3.5 4B is reported beside the others; it does not change the rule.

Qwen's answers (number: count): 2: 100, 3: 40, 4: 6, 5: 16. It almost never says 1: the prompt calls the candidates 1 to 5 but shows them as images 2 to 6, and Qwen mostly answers the image number. The rule says the prompt stays as it is, so the number above stands.
Diagnostic, not the rule's number: reading Qwen's answer as the image number (answer minus 1) gives 72/108 (66.7%) on scored mild+hard (95% interval 54.1 to 77.8).

Qwen: 0 answers needed a second try; 0 photos got no valid answer twice and count as "no match".

## Time and memory

| embedder | gallery (model load included) | s per query photo (load included) | peak GPU MB |
|---|---|---|---|
| clip | 20 s for 926 photos | 0.03 | 1907 |
| dinov2 | 5 s for 926 photos | 0.02 | 507 |
| megaloc | 11 s for 926 photos | 0.02 | 1178 |
| siglip2 | 55 s for 926 photos | 0.08 | 4966 |

LightGlue (DISK): 60.9 s for 1330 pairs (0.23 s per query photo, model load included), peak GPU 2965 MB.

Luna: 162 calls, 258185 input tokens, 34440 output tokens, 570 s in all (3.5 s per call).

Qwen3.5 4B: 162 calls, 205446 input tokens, 1460 output tokens, 478 s in all (3.0 s per call).

Ollama reports the Qwen3.5 4B model at 3.2 GB, of which 3.2 GB in GPU memory (context 16384, set by this test).

Qwen runs through Ollama's native /api/chat with thinking off, the schema as `format`, a context of 16384 tokens and temperature 0 (the model's default context of 262144 does not fit the GPU and runs partly on the CPU).

## Photos that every picker that ran gets wrong (1)

- hard/set_2/cd76a56d.jpg (repaired, data/old_photos/meridian_2018/G2031-02_3.jpeg)

## Caveats

- The test photos are AI-edited copies of 26 report photos, so the 156 real scored photos are 26 scenes. Use the intervals, not the point numbers alone.
- Calibration and scored photos come from the same 26 scenes (and the cutoffs, set on set_1, are scored on set_2 and set_3 of the same scenes).
- The seconds include model load. Qwen's answers use temperature 0; Luna's use the model's default settings.
- A pick is also right when it is the other copy of the right picture; the gallery merges copies, so this matters less than in Test 1.
