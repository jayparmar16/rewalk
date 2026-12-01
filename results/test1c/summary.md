# Test 1c results

Rules: plan.md, "Test 1c rules: a clearer picker prompt and local VLMs (fixed before running, 2026-12-01)". Made by `scripts/test1c.py`. The new photos are AI-edited copies of 26 report photos, so everything rests on 26 scenes. No paid call was made.

Prompt (the rules' text; the schema, the images and their order are Test 1b's):

> Image 1 is a new photo of a building. After it come {k} candidate photos from an older report, in order: the first one after image 1 is candidate 1, the next is candidate 2, and so on up to candidate {k}. Which candidate shows the same building element in the same place as image 1? The item may have changed (damage, repair) and the camera may have moved a little. Answer with the candidate number from 1 to {k}, not the image number, or 0 if none of them shows it.

Settings: Ollama `/api/chat`, thinking off, the schema as `format`, `num_ctx` 16384 (unless a model's section says otherwise) and the model's default sampling (no temperature sent). Test 1b's Qwen run used temperature 0, so that is a difference. An invalid answer is asked once more; a second one counts as no match.

## Step 1: the small check (Qwen3.5 4B, 20 photos)

The 104 scored mild+hard real photos (set_2 and set_3 of mild and hard), keys of the form `level/set_x/file`, sorted as text; the 20 are `random.Random(0).sample(sorted_keys, 20)`. Rule: at least 10 of 20 right means the fix makes a difference.

**Qwen3.5 4B: 3 of 20 right.** Answers (number: count): 0: 0, 1: 3, 2: 11, 3: 4, 4: 2, 5: 0. The fix does not make a difference by the rule, so the run stopped here (no step 2 or step 3), as the rules say.

Diagnostic only, not the rule's number: reading each answer as the image number (answer minus 1) would give 11 of 20.

| photo | answer | pick | right |
|---|---|---|---|
| hard/set_3/ec270f2b.jpg | 3 | p030_1 | False |
| mild/set_3/c6276b84.jpg | 4 | lyles_crouch_2021/p025_5 | False |
| mild/set_2/055f1fd9.jpg | 2 | p040_2 | False |
| hard/set_2/249e7d2a.jpg | 2 | p036_2 | False |
| hard/set_3/5e852619.jpg | 2 | p120_2 | False |
| mild/set_2/821059bf.jpg | 2 | p108_1 | False |
| mild/set_2/6c5fbee1.jpg | 2 | p031_1 | False |
| hard/set_3/fe1d259e.jpg | 2 | p147_1 | False |
| mild/set_3/ef504e31.jpg | 2 | lyles_crouch_2021/p023_3 | False |
| hard/set_3/95b20b36.jpg | 2 | p136_1 | False |
| mild/set_2/5df05462.jpg | 3 | p028_4 | False |
| hard/set_3/db4641e5.jpg | 2 | jh_johnson_2018/p106_3 | False |
| mild/set_2/daa18a28.jpg | 1 | p034_2 | True |
| hard/set_3/263ca7d9.jpg | 3 | p108_1 | False |
| mild/set_2/7d327ee3.jpg | 1 | p147_1 | True |
| hard/set_2/8905b3fb.jpg | 4 | p028_3 | False |
| hard/set_3/72c1f185.jpg | 2 | p037_2 | False |
| mild/set_3/c0d4bafe.jpg | 1 | p030_3 | True |
| hard/set_2/46dfce4a.jpg | 2 | p120_2 | False |
| mild/set_3/205c26df.jpg | 3 | p031_1 | False |

## Caveats

- Default sampling here, temperature 0 in Test 1b's Qwen run: a Qwen 1b-to-1c difference mixes the prompt and the sampling.
- Luna was not re-run with the new prompt, so Luna's number is for the old prompt.
- The photos are AI-edited copies of report photos, 26 scenes in all; the intervals are wide.
- The candidates are shown in MegaLoc's rank order and the right one is rank 1 for every real photo, so "always 1" would also score well. The answer counts show whether a model does that.
