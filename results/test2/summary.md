# Test 2 results (2026-11-30)

Rules: plan.md, "Test 2 rules (fixed before running, 2026-11-30)". Made by `scripts/test2.py`. Model: gpt-6-luna. Matcher: MegaLoc, first choice, cutoff 0.1889 (Test 1). The new photos are AI-edited copies of the report photos, which are likely easier to match than field photos.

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
| aligned | 78 | 33.3% | 80.8% | 83.3% | 83.3% | 82.5% (80.8% to 83.3%) |
| mild | 77 | 33.8% | 79.2% | 80.5% | 80.5% | 80.1% (79.2% to 80.5%) |
| hard | 76 | 34.2% | 72.4% | 72.4% | 81.6% | 75.4% (72.4% to 81.6%) |
| all | 231 | 33.8% | 77.5% | 78.8% | 81.8% | 79.4% (77.5% to 81.8%) |

### Balanced accuracy (mean recall of same, worse, repaired)

| level | photos | always same | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|---|
| aligned | 78 | 33.3% | 80.8% | 83.3% | 83.3% | 82.5% (80.8% to 83.3%) |
| mild | 77 | 33.3% | 79.4% | 80.6% | 80.7% | 80.2% (79.4% to 80.7%) |
| hard | 76 | 33.3% | 72.4% | 72.3% | 81.5% | 75.4% (72.3% to 81.5%) |
| all | 231 | 33.3% | 77.5% | 78.8% | 81.8% | 79.4% (77.5% to 81.8%) |

### Accuracy by edit type

| edit | level | photos | always same | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|---|---|
| same | aligned | 26 | 100.0% | 96.2% | 96.2% | 92.3% | 94.9% (92.3% to 96.2%) |
| same | mild | 26 | 100.0% | 92.3% | 88.5% | 92.3% | 91.0% (88.5% to 92.3%) |
| same | hard | 26 | 100.0% | 69.2% | 76.9% | 88.5% | 78.2% (69.2% to 88.5%) |
| same | all | 78 | 100.0% | 85.9% | 87.2% | 91.0% | 88.0% (85.9% to 91.0%) |
| worse | aligned | 26 | 0.0% | 96.2% | 96.2% | 96.2% | 96.2% (96.2% to 96.2%) |
| worse | mild | 25 | 0.0% | 92.0% | 88.0% | 92.0% | 90.7% (88.0% to 92.0%) |
| worse | hard | 25 | 0.0% | 96.0% | 88.0% | 96.0% | 93.3% (88.0% to 96.0%) |
| worse | all | 76 | 0.0% | 94.7% | 90.8% | 94.7% | 93.4% (90.8% to 94.7%) |
| repaired | aligned | 26 | 0.0% | 50.0% | 57.7% | 61.5% | 56.4% (50.0% to 61.5%) |
| repaired | mild | 26 | 0.0% | 53.8% | 65.4% | 57.7% | 59.0% (53.8% to 65.4%) |
| repaired | hard | 25 | 0.0% | 52.0% | 52.0% | 60.0% | 54.7% (52.0% to 60.0%) |
| repaired | all | 77 | 0.0% | 51.9% | 58.4% | 59.7% | 56.7% (51.9% to 59.7%) |

### Confusion tables (pooled over the 3 runs; rows = expected, columns = verdict)

**aligned** (234 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 74 | 4 | 0 | 0 | 0 |
| worse | 3 | 75 | 0 | 0 | 0 |
| repaired | 32 | 2 | 44 | 0 | 0 |

**mild** (231 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 71 | 6 | 1 | 0 | 0 |
| worse | 7 | 68 | 0 | 0 | 0 |
| repaired | 32 | 0 | 46 | 0 | 0 |

**hard** (228 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 61 | 7 | 10 | 0 | 0 |
| worse | 5 | 70 | 0 | 0 | 0 |
| repaired | 33 | 1 | 41 | 0 | 0 |

## End to end (all 246 photos; real: right match and right verdict; decoy: no match, or same_item no or unsure)

| level | photos | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|
| aligned | 82 | 81.7% | 84.1% | 84.1% | 83.3% (81.7% to 84.1%) |
| mild | 82 | 79.3% | 80.5% | 80.5% | 80.1% (79.3% to 80.5%) |
| hard | 82 | 72.0% | 72.0% | 80.5% | 74.8% (72.0% to 80.5%) |
| all | 246 | 77.6% | 78.9% | 81.7% | 79.4% (77.6% to 81.7%) |

## Consistency (real photos with a right match; a 3-way split is wrong for the majority)

| level | photos | all 3 runs agree | majority-vote accuracy | 3-way splits |
|---|---|---|---|---|
| aligned | 78 | 93.6% | 83.3% | 0 |
| mild | 77 | 85.7% | 80.5% | 0 |
| hard | 76 | 85.5% | 75.0% | 1 |
| all | 231 | 88.3% | 79.7% | 1 |

Real photos with a right match that are wrong in all 3 runs: 35 of 231. By item and edit (count of photos):

- meridian_2018_B2011-02 repaired: 3
- meridian_2018_B2021-01 repaired: 3
- meridian_2018_B2021-02 repaired: 3
- meridian_2018_B2022-01 repaired: 3
- meridian_2018_B2031-01 repaired: 3
- meridian_2018_B2031-02 repaired: 3
- meridian_2018_G2041-03 repaired: 3
- meridian_2018_G2041-03 worse: 3
- meridian_2018_B2011-03 repaired: 2
- meridian_2018_G2022-01 repaired: 2
- meridian_2018_B2032-01 same: 1
- meridian_2018_B3011-01 repaired: 1
- meridian_2018_B3011-02 same: 1
- meridian_2018_G2031-01 repaired: 1
- meridian_2018_G2031-01 same: 1

## Wrong-photo check (156 real photos in set_2 and set_3, each given the most similar wrong report photo; one call each)

Noticed = `same_item` is no or unsure, or the verdict is `cant_tell`. A failed call is left out.

| level | calls | noticed | failed calls |
|---|---|---|---|
| aligned | 52 | 18/52 (34.6%) | 0 |
| mild | 52 | 16/52 (30.8%) | 0 |
| hard | 52 | 20/52 (38.5%) | 0 |
| all | 156 | 54/156 (34.6%) | 0 |

| edit type | calls | noticed |
|---|---|---|
| same | 51 | 13/51 (25.5%) |
| worse | 54 | 24/54 (44.4%) |
| repaired | 51 | 17/51 (33.3%) |

| same_item | calls |
|---|---|
| yes | 103 |
| no | 43 |
| unsure | 10 |

Decoys that passed matching, per run (a decoy that is a loser has no verdict): 0 of 36 decoy-runs

| run | level | set | photo | status | same_item | verdict |
|---|---|---|---|---|---|---|

## Cost and time

Prices (constants in `scripts/test2.py`): $0.10 in and $0.50 out per 1M tokens (gpt-6-luna, Global, short context). Matching is local and costs nothing per photo. One verdict call per item, so per item = per call.

|  | tokens in | tokens out | dollars | seconds |
|---|---|---|---|---|
| per verdict call (693 calls) | 1345 | 168 | $0.00022 | 4.3 |
| per full report (26 items, one after another) | 34962 | 4374 | $0.0057 | 111 |

A new assessment costs about $10,000. One report of 26 items costs $0.0057 in Luna calls, which is 1 part in 1,759,569 of that.

Whole test: 849 calls (of the cap 950), 0 retries after a failed call, 0 re-asks of an invalid answer, 0 calls that still failed. Tokens: 1141372 in, 164494 out = $0.1964 (verdict runs: 931884 in, 116582 out = $0.1515; wrong-photo check: 209488 in, 47912 out = $0.0449).

Wall time: 145 s matching the 9 sets, 502 s making the calls (8 at a time) in the run that made them.
