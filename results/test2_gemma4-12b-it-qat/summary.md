# Test 2 results (2026-12-01)

Rules: plan.md, "Test 2 rules (fixed before running, 2026-11-30)". Made by `scripts/test2.py`. Model: gemma4:12b-it-qat. Matcher: MegaLoc, first choice, cutoff 0.1889 (Test 1). The new photos are AI-edited copies of the report photos, which are likely easier to match than field photos.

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
| aligned | 78 | 33.3% | 7.7% | 16.7% | 5.1% | 9.8% (5.1% to 16.7%) |
| mild | 77 | 33.8% | 3.9% | 2.6% | 5.2% | 3.9% (2.6% to 5.2%) |
| hard | 76 | 34.2% | 2.6% | 9.2% | 5.3% | 5.7% (2.6% to 9.2%) |
| all | 231 | 33.8% | 4.8% | 9.5% | 5.2% | 6.5% (4.8% to 9.5%) |

### Balanced accuracy (mean recall of same, worse, repaired)

| level | photos | always same | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|---|
| aligned | 78 | 33.3% | 7.7% | 16.7% | 5.1% | 9.8% (5.1% to 16.7%) |
| mild | 77 | 33.3% | 3.9% | 2.6% | 5.3% | 3.9% (2.6% to 5.3%) |
| hard | 76 | 33.3% | 2.6% | 9.2% | 5.3% | 5.7% (2.6% to 9.2%) |
| all | 231 | 33.3% | 4.8% | 9.5% | 5.2% | 6.5% (4.8% to 9.5%) |

### Accuracy by edit type

| edit | level | photos | always same | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|---|---|
| same | aligned | 26 | 100.0% | 7.7% | 11.5% | 0.0% | 6.4% (0.0% to 11.5%) |
| same | mild | 26 | 100.0% | 7.7% | 3.8% | 3.8% | 5.1% (3.8% to 7.7%) |
| same | hard | 26 | 100.0% | 3.8% | 11.5% | 0.0% | 5.1% (0.0% to 11.5%) |
| same | all | 78 | 100.0% | 6.4% | 9.0% | 1.3% | 5.6% (1.3% to 9.0%) |
| worse | aligned | 26 | 0.0% | 15.4% | 23.1% | 7.7% | 15.4% (7.7% to 23.1%) |
| worse | mild | 25 | 0.0% | 4.0% | 0.0% | 12.0% | 5.3% (0.0% to 12.0%) |
| worse | hard | 25 | 0.0% | 4.0% | 12.0% | 16.0% | 10.7% (4.0% to 16.0%) |
| worse | all | 76 | 0.0% | 7.9% | 11.8% | 11.8% | 10.5% (7.9% to 11.8%) |
| repaired | aligned | 26 | 0.0% | 0.0% | 15.4% | 7.7% | 7.7% (0.0% to 15.4%) |
| repaired | mild | 26 | 0.0% | 0.0% | 3.8% | 0.0% | 1.3% (0.0% to 3.8%) |
| repaired | hard | 25 | 0.0% | 0.0% | 4.0% | 0.0% | 1.3% (0.0% to 4.0%) |
| repaired | all | 77 | 0.0% | 0.0% | 7.8% | 2.6% | 3.5% (0.0% to 7.8%) |

### Confusion tables (pooled over the 3 runs; rows = expected, columns = verdict)

**aligned** (234 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 5 | 0 | 0 | 73 | 0 |
| worse | 0 | 12 | 0 | 66 | 0 |
| repaired | 7 | 0 | 6 | 65 | 0 |

**mild** (231 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 4 | 0 | 0 | 74 | 0 |
| worse | 2 | 4 | 3 | 66 | 0 |
| repaired | 5 | 2 | 1 | 70 | 0 |

**hard** (228 verdicts)

| expected | same | worse | repaired | cant_tell | error |
|---|---|---|---|---|---|
| same | 4 | 0 | 0 | 74 | 0 |
| worse | 0 | 8 | 4 | 63 | 0 |
| repaired | 5 | 0 | 1 | 69 | 0 |

## End to end (all 246 photos; real: right match and right verdict; decoy: no match, or same_item no or unsure)

| level | photos | run 1 | run 2 | run 3 | mean (range) |
|---|---|---|---|---|---|
| aligned | 82 | 12.2% | 20.7% | 9.8% | 14.2% (9.8% to 20.7%) |
| mild | 82 | 8.5% | 7.3% | 9.8% | 8.5% (7.3% to 9.8%) |
| hard | 82 | 7.3% | 13.4% | 9.8% | 10.2% (7.3% to 13.4%) |
| all | 246 | 9.3% | 13.8% | 9.8% | 11.0% (9.3% to 13.8%) |

## Consistency (real photos with a right match; a 3-way split is wrong for the majority)

| level | photos | all 3 runs agree | majority-vote accuracy | 3-way splits |
|---|---|---|---|---|
| aligned | 78 | 70.5% | 7.7% | 0 |
| mild | 77 | 77.9% | 0.0% | 2 |
| hard | 76 | 75.0% | 2.6% | 1 |
| all | 231 | 74.5% | 3.5% | 3 |

Real photos with a right match that are wrong in all 3 runs: 194 of 231. By item and edit (count of photos):

- meridian_2018_B2011-01 same: 3
- meridian_2018_B2011-02 repaired: 3
- meridian_2018_B2011-03 repaired: 3
- meridian_2018_B2013-01 repaired: 3
- meridian_2018_B2013-01 same: 3
- meridian_2018_B2013-01 worse: 3
- meridian_2018_B2021-01 repaired: 3
- meridian_2018_B2021-01 same: 3
- meridian_2018_B2021-02 repaired: 3
- meridian_2018_B2021-02 same: 3
- meridian_2018_B2021-02 worse: 3
- meridian_2018_B2021-03 repaired: 3
- meridian_2018_B2021-03 same: 3
- meridian_2018_B2021-03 worse: 3
- meridian_2018_B2022-01 repaired: 3

## Wrong-photo check (156 real photos in set_2 and set_3, each given the most similar wrong report photo; one call each)

Noticed = `same_item` is no or unsure, or the verdict is `cant_tell`. A failed call is left out.

| level | calls | noticed | failed calls |
|---|---|---|---|
| aligned | 52 | 45/52 (86.5%) | 0 |
| mild | 52 | 45/52 (86.5%) | 0 |
| hard | 52 | 48/52 (92.3%) | 0 |
| all | 156 | 138/156 (88.5%) | 0 |

| edit type | calls | noticed |
|---|---|---|
| same | 51 | 45/51 (88.2%) |
| worse | 54 | 50/54 (92.6%) |
| repaired | 51 | 43/51 (84.3%) |

| same_item | calls |
|---|---|
| yes | 25 |
| no | 85 |
| unsure | 46 |

Decoys that passed matching, per run (a decoy that is a loser has no verdict): 0 of 36 decoy-runs

| run | level | set | photo | status | same_item | verdict |
|---|---|---|---|---|---|---|

## Compared with Luna (Test 2, gpt-6-luna)

| measure | gemma4:12b-it-qat | Luna |
|---|---|---|
| verdict accuracy (all levels, mean of 3 runs) | 6.5% | 79.4% |
| balanced accuracy | 6.5% | 79.4% |
| accuracy on same photos | 5.6% | 88.0% |
| accuracy on worse photos | 10.5% | 93.4% |
| accuracy on repaired photos | 3.5% | 56.7% |
| all 3 runs agree | 74.5% | 88.3% |
| wrong-photo noticed | 88.5% | 34.6% |
| seconds per verdict call | 3.1 | 4.3 |

Local settings: Ollama `/api/chat`, thinking off, options {'num_ctx': 16384}, one call at a time, the model's default sampling. Luna ran 8 calls at a time, so its seconds per call are not a like-for-like speed. Matching is deterministic and shared with Luna's run (runs/test2/match), so no matching time is counted here.

Local runs send both images in one message. Gemma 4 on Ollama 0.40.18 sees only one image in such a message, so its numbers here are not a fair test; see plan.md, Test 1d.

## Cost and time

Local model on this machine: $0 per call. Matching is local too. One verdict call per item, so per item = per call.

|  | tokens in | tokens out | dollars | seconds |
|---|---|---|---|---|
| per verdict call (693 calls) | 732 | 32 | $0.00000 | 3.1 |
| per full report (26 items, one after another) | 19034 | 828 | $0.0000 | 81 |



Whole test: 849 calls (of the cap 1200), 0 retries after a failed call, 0 re-asks of an invalid answer, 0 calls that still failed. Tokens: 621472 in, 27091 out = $0.0000 (verdict runs: 507330 in, 22060 out = $0.0000; wrong-photo check: 114142 in, 5031 out = $0.0000).

Wall time: 0 s matching the 9 sets, 2649 s making the calls (1 at a time) in the run that made them.
