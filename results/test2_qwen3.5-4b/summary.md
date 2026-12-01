# Test 2 results (2026-12-01)

Rules: plan.md, "Test 2 rules (fixed before running, 2026-11-30)". Made by `scripts/test2.py`. Model: qwen3.5:4b. Matcher: MegaLoc, first choice, cutoff 0.1889 (Test 1). The new photos are AI-edited copies of the report photos, which are likely easier to match than field photos.

- Photos: 246 in 9 sets (set_1 to set_3 of aligned, mild, hard), 12 of them decoys. 3 runs.
- Matching is deterministic, so each set was matched once (`pipeline.run`, verdicts off) and the 3 runs share it. Each run is its own set of verdict calls, made with `verdict.get_verdict` on the same images and page text the pipeline uses.
- A verdict is right when it equals `expected_verdict`; `cant_tell` and a failed call count as wrong. Verdicts are scored on real photos with a right match (all 9 sets).

## Date check

Photos set aside by the date check: 0

Report date 2018-03-14.

## Matching (set_2 and set_3, the Test 1 method: a right pick is the same picture as the key's, or no match for a decoy)

| group | photos | right |
|---|---|---|
| aligned | 54 | 54/54 (100.0%) |
| mild | 54 | 53/54 (98.1%) |
| hard | 54 | 52/54 (96.3%) |
| all | 162 | 159/162 (98.1%) |

| edit type | photos | right |
|---|---|---|
| same | 51 | 51/51 (100.0%) |
| worse | 54 | 52/54 (96.3%) |
| repaired | 51 | 50/51 (98.0%) |
| decoy | 6 | 6/6 (100.0%) |

Photos that matched a report photo but lost to a newer photo of it (no verdict is made for them): 0

## Verdicts (real photos with a right match)

Mean over the 3 runs, with the lowest and highest run in brackets. Baseline: always answering "same", on the same photos.

### Accuracy

| level | photos | always same | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|---|
| aligned | 78 | 33.3% | 44.9% | 44.9% | 42.3% | 44.0% (42.3% to 44.9%) |
| mild | 77 | 33.8% | 35.1% | 44.2% | 39.0% | 39.4% (35.1% to 44.2%) |
| hard | 76 | 34.2% | 26.3% | 18.4% | 14.5% | 19.7% (14.5% to 26.3%) |
| all | 231 | 33.8% | 35.5% | 35.9% | 32.0% | 34.5% (32.0% to 35.9%) |

### Balanced accuracy (mean recall of same, worse, repaired)

| level | photos | always same | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|---|
| aligned | 78 | 33.3% | 44.9% | 44.9% | 42.3% | 44.0% (42.3% to 44.9%) |
| mild | 77 | 33.3% | 35.1% | 44.2% | 39.1% | 39.5% (35.1% to 44.2%) |
| hard | 76 | 33.3% | 26.5% | 18.6% | 14.6% | 19.9% (14.6% to 26.5%) |
| all | 231 | 33.3% | 35.7% | 36.1% | 32.2% | 34.6% (32.2% to 36.1%) |

### Accuracy by edit type

| edit | level | photos | always same | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|---|---|
| same | aligned | 26 | 100.0% | 11.5% | 11.5% | 3.8% | 9.0% (3.8% to 11.5%) |
| same | mild | 26 | 100.0% | 11.5% | 11.5% | 0.0% | 7.7% (0.0% to 11.5%) |
| same | hard | 26 | 100.0% | 11.5% | 3.8% | 3.8% | 6.4% (3.8% to 11.5%) |
| same | all | 78 | 100.0% | 11.5% | 9.0% | 2.6% | 7.7% (2.6% to 11.5%) |
| worse | aligned | 26 | 0.0% | 65.4% | 53.8% | 65.4% | 61.5% (53.8% to 65.4%) |
| worse | mild | 25 | 0.0% | 40.0% | 48.0% | 48.0% | 45.3% (40.0% to 48.0%) |
| worse | hard | 25 | 0.0% | 44.0% | 16.0% | 20.0% | 26.7% (16.0% to 44.0%) |
| worse | all | 76 | 0.0% | 50.0% | 39.5% | 44.7% | 44.7% (39.5% to 50.0%) |
| repaired | aligned | 26 | 0.0% | 57.7% | 69.2% | 57.7% | 61.5% (57.7% to 69.2%) |
| repaired | mild | 26 | 0.0% | 53.8% | 73.1% | 69.2% | 65.4% (53.8% to 73.1%) |
| repaired | hard | 25 | 0.0% | 24.0% | 36.0% | 20.0% | 26.7% (20.0% to 36.0%) |
| repaired | all | 77 | 0.0% | 45.5% | 59.7% | 49.4% | 51.5% (45.5% to 59.7%) |

### Confusion tables (pooled over the 3 runs; rows = expected, columns = verdict)

**aligned** (234 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 7 | 5 | 38 | 28 | 0 |
| worse | 6 | 48 | 5 | 19 | 0 |
| repaired | 2 | 4 | 48 | 24 | 0 |

**mild** (231 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 6 | 4 | 25 | 43 | 0 |
| worse | 2 | 34 | 10 | 29 | 0 |
| repaired | 2 | 3 | 51 | 22 | 0 |

**hard** (228 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 5 | 9 | 22 | 42 | 0 |
| worse | 2 | 20 | 15 | 38 | 0 |
| repaired | 4 | 6 | 20 | 45 | 0 |

## End to end (all 246 photos; real: right match and right verdict; decoy: no match, or same_item no or unsure)

| level | photos | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|
| aligned | 82 | 47.6% | 47.6% | 45.1% | 46.7% (45.1% to 47.6%) |
| mild | 82 | 37.8% | 46.3% | 41.5% | 41.9% (37.8% to 46.3%) |
| hard | 82 | 29.3% | 22.0% | 18.3% | 23.2% (18.3% to 29.3%) |
| all | 246 | 38.2% | 38.6% | 35.0% | 37.3% (35.0% to 38.6%) |

## Consistency (real photos with a right match; a 3-way split is wrong for the majority)

| level | photos | all 3 runs agree | majority-vote accuracy | 3-way splits |
|---|---|---|---|---|
| aligned | 78 | 37.2% | 44.9% | 9 |
| mild | 77 | 28.6% | 37.7% | 3 |
| hard | 76 | 26.3% | 11.8% | 10 |
| all | 231 | 30.7% | 31.6% | 22 |

Real photos with a right match that are wrong in all 3 runs: 96 of 231. By item and edit (count of photos):

- meridian_2018_B2011-01 same: 3
- meridian_2018_B2021-01 same: 3
- meridian_2018_B2021-03 same: 3
- meridian_2018_B2022-01 same: 3
- meridian_2018_B2022-01 worse: 3
- meridian_2018_B2031-01 same: 3
- meridian_2018_B3011-02 same: 3
- meridian_2018_G2022-01 repaired: 3
- meridian_2018_G2031-01 same: 3
- meridian_2018_G2033-01 same: 3
- meridian_2018_G2041-01 same: 3
- meridian_2018_G2041-02 same: 3
- meridian_2018_G2041-04 same: 3
- meridian_2018_G2042-01 same: 3
- meridian_2018_G2042-02 same: 3

## Wrong-photo check (156 real photos in set_2 and set_3, each given the most similar wrong report photo; one call each)

Noticed = `same_item` is no or unsure, or the verdict is `cant_tell`. A failed call is left out.

| level | calls | noticed | failed calls |
|---|---|---|---|
| aligned | 52 | 32/52 (61.5%) | 0 |
| mild | 52 | 39/52 (75.0%) | 0 |
| hard | 52 | 41/52 (78.8%) | 0 |
| all | 156 | 112/156 (71.8%) | 0 |

| edit type | calls | noticed |
|---|---|---|
| same | 51 | 32/51 (62.7%) |
| worse | 54 | 42/54 (77.8%) |
| repaired | 51 | 38/51 (74.5%) |

| same_item | calls |
|---|---|
| yes | 44 |
| no | 112 |
| unsure | 0 |

Decoys that passed matching, per run (a decoy that is a loser has no verdict): 0 of 36 decoy-runs

| run | level | set | photo | status | same_item | verdict |
|---|---|---|---|---|---|---|

## Compared with Luna (Test 2, gpt-6-luna)

| measure | qwen3.5:4b | Luna |
|---|---|---|
| verdict accuracy (all levels, mean of 3 runs) | 34.5% | 79.4% |
| balanced accuracy | 34.6% | 79.4% |
| accuracy on same photos | 7.7% | 88.0% |
| accuracy on worse photos | 44.7% | 93.4% |
| accuracy on repaired photos | 51.5% | 56.7% |
| all 3 runs agree | 30.7% | 88.3% |
| wrong-photo noticed | 71.8% | 34.6% |
| seconds per verdict call | 3.0 | 4.3 |

Local settings: Ollama `/api/chat`, thinking off, options {'num_ctx': 16384}, one call at a time, the model's default sampling. Luna ran 8 calls at a time, so its seconds per call are not a like-for-like speed. Matching is deterministic and shared with Luna's run (runs/test2/match), so no matching time is counted here.

Local runs send both images in one message. Gemma 4 on Ollama 0.40.18 sees only one image in such a message, so its numbers here are not a fair test; see plan.md, Test 1d.

## Cost and time

Local model on this machine: $0 per call. Matching is local too. One verdict call per item, so per item = per call.

|  | tokens in | tokens out | dollars | seconds |
|---|---|---|---|---|
| per verdict call (693 calls) | 1125 | 56 | $0.00000 | 3.0 |
| per full report (26 items, one after another) | 29239 | 1463 | $0.0000 | 78 |



Whole test: 849 calls (of the cap 1200), 0 retries after a failed call, 0 re-asks of an invalid answer, 0 calls that still failed. Tokens: 954563 in, 48484 out = $0.0000 (verdict runs: 779343 in, 38983 out = $0.0000; wrong-photo check: 175220 in, 9501 out = $0.0000).

Wall time: 0 s matching the 9 sets, 2577 s making the calls (1 at a time) in the run that made them.
