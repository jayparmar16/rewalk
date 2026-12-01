# Test 1e results

Rules: plan.md, "Test 1e rules: thinking on and one worked example for local VLMs (fixed before running, 2026-12-01)". Made by `scripts/test1e.py`. The new photos are AI-edited copies of 26 report photos, so everything rests on 26 scenes; 10 photos per cell is a very small check. No paid call was made.

Setups: **T** = thinking on, the reason comes first in the answer. **TE** = T plus one worked example, sent as earlier turns before the real question. Settings: Ollama `/api/chat`, `think: true`, the schema as `format`, the model's default sampling, one image per message, an invalid answer (or one that ran out of context) is asked once more; a second one counts as no match (picker) or a failed verdict.

## Fit check

- qwen3.5:4b: 3 picker T calls took 141, 60, 116 s (the first includes loading); `ollama ps`: 3.6 GB loaded, 3.6 GB in GPU memory, so 100% GPU; `num_ctx` 32768; thinking accepted.
- gemma4:12b-it-qat: 3 picker T calls took 16, 30, 25 s (the first includes loading); `ollama ps`: 7.0 GB loaded, 7.0 GB in GPU memory, so 100% GPU; `num_ctx` 32768; thinking accepted.

## The worked examples and the message layout

Picker example (TE): `hard/set_1/01505b03.jpg` (set_1, hard); right report photo group ['p041_1']; its Test 1b top 5 in MegaLoc's order ['p041_1', 'p040_2', 'p042_1', 'p089_2', 'p040_1'], with the right candidate moved to C: ['p042_1', 'p040_2', 'p041_1', 'p089_2', 'p040_1'].

Past turns of every TE picker call (then the same shape for the real photo, without the assistant message). With the example sent first, one image per message:



```
user     | New photo:  [image]
user     | Candidate A:  [image]
user     | Candidate B:  [image]
user     | Candidate C:  [image]
user     | Candidate D:  [image]
user     | Candidate E:  [image]
user     | Above are a new photo of a building and 5 candidate photos from an older report, labelled Candidate A to Candidate E. Which candidate shows the same building element in the same place as the new photo? The item may have changed (damage, repair) and the camera may have moved a little. Answer with the candidate's letter, or "none" if none of them shows it.
assistant| {"reason": "The new photo shows the same building element as Candidate C, in the same place, from a slightly different angle.", "choice": "C"}
```

Verdict example (TE): `mild/set_1/00cb1693.jpg` (expected verdict repaired, match right: report photo p168_4). Past turns, then the real ones in the same shape:



```
user     | Image 1:  [image]
user     | Image 2:  [image]
user     | You are checking a building condition assessment. Image 1 is an old photo from the report. Image 2 is a newer photo that may show the same item. Both may be AI-edited.

The text of the report page(s) the old photo is on:
---
C11 
 
 
Hayat Brown LLC 
Page 168 of 221 
Powered by iPlan™ © 4tell™ Solutions, LP  
 
 
 
 
Metal Floor Grating  
 
 
 
Metal Floor Grating 
 
 
 
Vinyl Tile Flooring :- Typical vct flooring 
 
 
 
Vinyl Tile Flooring 
 

 
 
 
C11 
 
 
Hayat Brown LLC 
Page 208 of 221 
Powered by iPlan™ © 4tell™ Solutions, LP  
 
 
 
 
Retaining Wall - Older  
 
 
 
Retaining Wall - Older 
 
 
 
Retaining Wall - Older  
 
 
 
Play Equipment
---

Answer in JSON:
- same_item: "yes" if both photos show the same building element in the same place, "no" if not, "unsure" if you can't tell.
- verdict: "same" if its condition is unchanged, "worse" if it has deteriorated, "repaired" if it has been repaired, replaced or cleaned up, "cant_tell" if you can't compare them (use this whenever same_item is not "yes").
- reason: one short line saying what you see.
assistant| {"reason": "The same building element in the same place; the damage in the old photo has been fixed in the new one.", "same_item": "yes", "verdict": "repaired"}
```

## Step 1: picker, 10 photos (the first 10 of Test 1c's 20 sample, in sampled order; passes at 5 of 10)

| model | setup | right | passes | answers | s/call | tokens out/call | thinking chars/call | context full | invalid twice |
|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b | T | 8/10 | yes | A: 8, B: 0, C: 1, D: 1, E: 0, none: 0, invalid: 0 | 65.1 | 8505 | 33576 | 0 | 0 |
| qwen3.5:4b | TE | 6/10 | yes | A: 6, B: 2, C: 0, D: 1, E: 1, none: 0, invalid: 0 | 84.1 | 10758 | 43058 | 1 | 0 |
| gemma4:12b-it-qat | T | 6/10 | yes | A: 6, B: 2, C: 0, D: 0, E: 0, none: 2, invalid: 0 | 28.8 | 1813 | 6624 | 0 | 0 |
| gemma4:12b-it-qat | TE | 5/10 | yes | A: 5, B: 1, C: 2, D: 0, E: 0, none: 2, invalid: 0 | 37.1 | 2359 | 8439 | 0 | 0 |

Seconds, tokens and thinking are per call (an answer with a second try counts both calls). Tokens out are Ollama's `eval_count`, thinking included. The right candidate is MegaLoc's rank 1 for every real photo (position A in the real question), so "always A" scores 10 of 10; in the example it sits at C.

## Step 1: verdicts, 10 real photos of set_2 and set_3 (right match; worth a full run at 7 of 10 and at most 1 behind Luna)

The 10: hard/set_3/e40f8602.jpg, mild/set_2/506be5f5.jpg, aligned/set_2/7e728ca9.jpg, hard/set_2/48f825ea.jpg, mild/set_3/2dc1e33d.jpg, mild/set_2/eb5296f8.jpg, mild/set_2/055f1fd9.jpg, hard/set_3/093bedf1.jpg, mild/set_2/d1319a40.jpg, hard/set_3/a40e14f2.jpg.

| model | setup | right | Luna run 1, same 10 | always same, same 10 | worth a full run | verdicts | s/call | tokens out/call | thinking chars/call | context full | failed twice | est. full Test 2 (849 calls) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b | T | 7/10 | 8/10 | 4/10 | yes | same: 2, worse: 5, repaired: 3, cant_tell: 0, failed: 0 | 51.6 | 6714 | 25939 | 0 | 0 | 12.2 h |
| qwen3.5:4b | TE | 3/10 | 8/10 | 4/10 | no | same: 0, worse: 3, repaired: 5, cant_tell: 2, failed: 0 | 72.6 | 9354 | 34410 | 1 | 0 | 17.1 h |
| gemma4:12b-it-qat | T | 0/10 | 8/10 | 4/10 | no | same: 0, worse: 0, repaired: 0, cant_tell: 10, failed: 0 | 27.9 | 1807 | 5938 | 0 | 0 | 6.6 h |
| gemma4:12b-it-qat | TE | 7/10 | 8/10 | 4/10 | yes | same: 3, worse: 4, repaired: 2, cant_tell: 1, failed: 0 | 13.5 | 743 | 2702 | 0 | 0 | 3.2 h |

Expected verdicts of the 10: {'worse': 6, 'same': 4}. The full Test 2 run with thinking is not part of Test 1e; its time is estimated in the last column and the user decides.

## Step 2: picker, all 162 scored photos, each model's best passing setup

**qwen3.5:4b, setup T: not run.** The measured time says 3.3 h for the remaining photos, more than the 3 h limit in the rules; the user decides.

### gemma4:12b-it-qat, setup T

Per call: seconds / tokens out / thinking chars / context full / invalid twice: 34.9 / 2255 / 8194 / 0 / 0.

Right picks by level:

| group | photos | right |
|---|---|---|
| aligned | 54 | 30/54 (55.6%) |
| mild | 54 | 29/54 (53.7%) |
| hard | 54 | 30/54 (55.6%) |
| mild+hard | 108 | 59/108 (54.6%) |
| all scored | 162 | 89/162 (54.9%) |

Scored mild+hard: 59/108 (54.6%); 95% scene bootstrap interval 43.1 to 66.7 (%). Answers: A: 88, B: 20, C: 12, D: 17, E: 1, none: 24, invalid: 0.

### Beside Test 1b

| picker | scored mild+hard | 95% interval (%) | all 162 scored |
|---|---|---|---|
| first choice (Test 1b, cutoff 0.2801) | 97/108 (89.8%) | 80.2 to 97.1 | 150/162 (92.6%) |
| Luna gpt-6-luna (Test 1b, old prompt, not re-run) | 102/108 (94.4%) | 89.2 to 98.3 | 153/162 (94.4%) |
| gemma4:12b-it-qat, T (Test 1e) | 59/108 (54.6%) | 43.1 to 66.7 | 89/162 (54.9%) |

## Caveats

- 10 photos per cell: one photo is 10 points. These are checks, not measurements, and the pass rules are the rules' (5 of 10 for the picker, 7 of 10 and at most 1 behind Luna for verdicts).
- The new photos are AI-edited copies of report photos, 26 scenes in all.
- Luna's answers are run 1 of Test 2 (its prompt there had both images in one message and no `Image 1:` labels; the local models here have one image per message), so the format differs.
- Default sampling for the local models, so a re-run with fresh calls could differ; the cache makes this report repeatable.
