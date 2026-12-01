# Test 1d results

Rules: plan.md, "Test 1d rules: lettered candidates, Gemma 4 and local verdicts (fixed before running, 2026-12-01)". Made by `scripts/test1d.py`. The new photos are AI-edited copies of 26 report photos, so everything rests on 26 scenes. No paid call was made.

Letter prompt (the rules' text; before each image goes a text label, `New photo:` then `Candidate A:` to `Candidate E:`, in MegaLoc's rank order; the question comes last; the answer is a letter or "none"):

> Above are a new photo of a building and {k} candidate photos from an older report, labelled Candidate A to Candidate {last}. Which candidate shows the same building element in the same place as the new photo? The item may have changed (damage, repair) and the camera may have moved a little. Answer with the candidate's letter, or "none" if none of them shows it.

Settings: Ollama `/api/chat`, thinking off, the schema as `format`, `num_ctx` 16384 unless a section says otherwise, the model's default sampling, one message per label and image, the question as the last message. An invalid answer is asked once more; a second one counts as no match.

## Step 1: the 20-photo check

The same 20 photos as Test 1c (`random.Random(0).sample` of the sorted keys of the 104 scored mild+hard real photos). A prompt passes at 10 or more of 20 right. Qwen with the number prompt is Test 1c's cached run (not repeated).

| model | prompt | right of 20 | passes | answers |
|---|---|---|---|---|
| qwen3.5:4b | letters (Candidate A to E) | 4/20 | no | none: 0, A: 4, B: 6, C: 4, D: 4, E: 2 |
| qwen3.5:4b | numbers (Test 1c prompt) | 3/20 | no | 0: 0, 1: 3, 2: 11, 3: 4, 4: 2, 5: 0 |
| gemma4:12b-it-qat | letters (Candidate A to E) | 11/20 | yes | none: 3, A: 11, B: 5, C: 0, D: 1, E: 0 |
| gemma4:12b-it-qat | numbers (Test 1c prompt) | 7/20 | no | 0: 2, 1: 7, 2: 9, 3: 1, 4: 0, 5: 1 |

Best prompt per model (more right; a tie goes to letters; it must pass): qwen3.5:4b: none passed, so no step 2; gemma4:12b-it-qat: letters (Candidate A to E)

## Step 2: all 162 scored photos

### gemma4:12b-it-qat, letters (Candidate A to E)

162 calls for 162 photos. Seconds per call: mean 3.1, median 3.0 (the first call includes loading the model). Options sent: {'num_ctx': 16384}. Answers that needed a second try: 0; photos with no valid answer twice (count as no match): 0.
`ollama ps` after 5 calls: 6.9 GB loaded, 6.9 GB of it in GPU memory (context 16384).

Right picks by level:

| group | photos | right |
|---|---|---|
| aligned | 54 | 30/54 (55.6%) |
| mild | 54 | 31/54 (57.4%) |
| hard | 54 | 27/54 (50.0%) |
| mild+hard | 108 | 58/108 (53.7%) |
| all scored | 162 | 88/162 (54.3%) |

Right picks by edit type, mild+hard:

| edit type | photos | right |
|---|---|---|
| same | 34 | 20/34 (58.8%) |
| worse | 36 | 19/36 (52.8%) |
| repaired | 34 | 17/34 (50.0%) |
| decoy | 4 | 2/4 (50.0%) |

Right picks by edit type, all scored:

| edit type | photos | right |
|---|---|---|
| same | 51 | 29/51 (56.9%) |
| worse | 54 | 27/54 (50.0%) |
| repaired | 51 | 29/51 (56.9%) |
| decoy | 6 | 3/6 (50.0%) |

Scored mild+hard: 58/108 (53.7%); 95% scene bootstrap interval 41.2 to 65.8 (%).

Answers, all scored: none: 22, A: 86, B: 19, C: 14, D: 11, E: 10. On the 156 real photos the right candidate is the top 1 for all of them, so the right answer is 1 / A (or a copy of it).

### Beside Test 1b

| picker | scored mild+hard | 95% interval (%) | all 162 scored |
|---|---|---|---|
| first choice (Test 1b, cutoff 0.2801) | 97/108 (89.8%) | 80.2 to 97.1 | 150/162 (92.6%) |
| Luna gpt-6-luna (Test 1b, old prompt, not re-run) | 102/108 (94.4%) | 89.2 to 98.3 | 153/162 (94.4%) |
| Qwen3.5 4B (Test 1b, old prompt, temperature 0) | 0/108 (0.0%) | 0.0 to 0.0 | 0/162 (0.0%) |
| gemma4:12b-it-qat, letters | 58/108 (53.7%) | 41.2 to 65.8 | 88/162 (54.3%) |

Luna was not re-run (that would cost money) and has the old prompt (numbers, no labels); the local models have the letter or number prompt of their section, so the formats differ and Luna is not directly comparable.

## Caveats

- Default sampling for the local models; Luna's calls also used its defaults, but Test 1b's Qwen run used temperature 0.
- Luna was not re-run, and had the number prompt; letters and numbers differ in format, so Luna is not directly comparable.
- The new photos are AI-edited copies of report photos, 26 scenes in all, so the intervals are wide.
- Found while checking Test 2: Gemma 4 on Ollama 0.40.18 sees only one image of a message that holds several (3 colour images sent in one message gave 1 seen; one image per message gave 3). The number prompt sends all 6 images in one message, so Gemma's number result is handicapped; the letter prompt sends one image per message and is not.
- The right candidate is MegaLoc's rank 1 for every real photo and the candidates are shown in rank order, so "always A" or "always 1" would also score well. The answer counts show whether a model does that.
