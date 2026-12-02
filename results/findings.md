# Re-Walk research findings

One running record of the useful numbers, newest first. Each line points to where the full result lives: `plan.md` ("… done" sections) and `results/<test>/summary.md`. Add a line whenever a test or check finishes.

**Test photos.** These are AI-edited copies of report photos, unless a line says otherwise. Meridian is 26 items. Dallas is 25 photos × 5 categories. "mild+hard" is the 108 scored mild and hard photos of Meridian (set_2 and set_3).

## Data and test photos

| Date | Finding | Numbers | Source |
|---|---|---|---|
| 2026-12-01 | Dallas matching check (MegaLoc, cutoff 0.18, picker first, no verdicts, 72-photo gallery) | all 5 folders: 25/25 on their own report photo, 0 wrong, 0 no match, top-1 and top-5 25/25 each (125/125). Lowest score per folder: same 0.361, minor 0.387, moderate 0.281, severe 0.211, repaired 0.228. The photos' stored date (2026-11-14) is after the report's (2026-02-20), so none was set aside | plan.md "Dallas test set: done" |
| 2026-12-01 | Dallas eye check (user) | 112 of 125 right; **13 of 25 minor too subtle** (all other categories right). The 13 were remade with a generic size-based minor wording (3–5% of the photo, "fairly easy to spot, but not obvious"), $1.45 | `data/test_set_dallas/answer_key.csv` (`checked`) |
| 2026-12-01 | Dallas set made | 125 images (25 photos × same, minor, moderate, severe, repaired). `gpt-image-1.5`, high fidelity, about 6,500 tokens in and 1,900 out per image, about $13.84 in all (price not confirmed). 29 of 72 report photos were usable. | `data/test_set_dallas/` |
| 2026-12-01 | Every Dallas report photo already shows a named deficiency, so "repaired" is a fair test there | on Meridian, "repaired" was fair for 5 of 26 items (11 had no visible damage, 10 were doubtful) | `data/report_context.md`, `data/report_context_dallas.csv` |
| 2026-12-01 | Minor damage edits come out too subtle | Meridian: 3 of 5 samples invisible to a person. Dallas: 2 of 5 nearly identical to "same", so the wording was strengthened | plan.md "Lessons for making AI-edited test photos" |
| 2026-12-01 | The AI "same" edit is a re-draw, not a copy (pavers move, signs vanish) | verdict tests no longer score "same" | plan.md "Severity photo set" |
| 2026-12-01 | Mild and hard test photos have blur added in code | hard is left out of verdict tests | `scripts/make_capture_variations.py` |
| 2026-12-01 | The Meridian PDF holds almost no condition text | 1 of 26 items has assessor comments; there is no narrative | `data/report_context.md` |

## Matching (step 3 embedder, step 4 picker)

| Date | Finding | Numbers | Source |
|---|---|---|---|
| 2026-12-01 | **Default: MegaLoc #1 with cutoff 0.18** (the user's choice). The LightGlue and VLM pickers were removed from the app (code kept). | 0.18: 105/108 mild+hard; with distractors, 1 of 6 decoys and 3 of 40 new negatives matched; 0 on Meridian alone | plan.md "Test 1f: done" |
| 2026-12-01 | Test 1f: a cutoff set with negatives that can't find their own report | 0.2011 → 104/108 (96.3%, 89.5–100); 0.1889 → 105/108; 0.2801 → 97/108; Luna 102/108 | `results/test1f/` |
| 2026-12-01 | MegaLoc's #1 is the right photo for every real mild+hard photo | 104/104, so the picker only has to decide "match or no match" | plan.md "Test 1e: done" |
| 2026-12-01 | Test 1b: harder gallery (+701 photos from 8 other reports) | top-1 MegaLoc 104, DINOv2 87, SigLIP 2 84, CLIP 67 (of 104); AUROC 0.984 / 0.916 / 0.453 / 0.589 | `results/test1b/` |
| 2026-12-01 | Test 1b pickers on MegaLoc's top 5 | first choice 97/108 (cutoff 0.2801), Luna 102, LightGlue 71, Qwen 0 (it answered the image number) | `results/test1b/` |
| 2026-12-01 | Speed and memory (per query photo) | MegaLoc 0.02 s, 1.2 GB; LightGlue 0.23 s, 3.0 GB; Luna picker 3.5 s, $0.00027 | plan.md "Test 1b: done" |
| 2026-11-30 | Test 1 (Meridian only) | MegaLoc first choice 105/108 at 0.1889; LightGlue lost (wrong photos up to 24 inliers, right ones as low as 11) | `results/test1/` |

## Local VLMs as picker (Tests 1c–1e)

| Date | Finding | Numbers | Source |
|---|---|---|---|
| 2026-12-01 | Thinking on (1e) | Gemma 12B 59/108 (1d without thinking: 58); Qwen 4B not run on all photos (about 3.3 h); 14–84 s per call | `results/test1e/` |
| 2026-12-01 | Letters A–E (1d) | Qwen 4B 4/20, Gemma 12B 11/20 and then 58/108; Gemma answers "A" about half the time | `results/test1d/` |
| 2026-12-01 | Ollama bug: Gemma 4 (0.40.18) loses images | several images in one message → it sees one; a small image before a large one → both read as the large one | plan.md "Test 1d: done", "Test 1e: done" |

## Verdicts (step 6)

| Date | Finding | Numbers | Source |
|---|---|---|---|
| 2026-12-01 | **Test 5: selective prediction (`k = 5`, Test 3b prompt, Dallas 125 pairs + Meridian Test 2 `k = 3` cross-check)** — how much can be auto-approved at <= 5% risk? | **Luna (`k = 5`, $0.237 new spend):** scored mean 89.4/100 (majority 90: minor 17, moderate 24, severe 25, repaired 24; same 16/25). On all 125: `5/5` alone 88.0% cov / 9.1% risk (10/110 err); `flag_same` alone 80.0% / 10.0% risk; **`non-same & 5/5` reaches 72.0% cov (90/125) at 3.3% risk (96.7% prec., 3 err)** (on scored 100: 88.0% cov at 1.1% risk). Replicates on **Meridian Test 2 (`k = 3`, 231 pairs)**: `3/3` alone 88.3% / 16.7% risk, `flag_same` alone 55.0% / 8.7% risk, **`non-same & 3/3` 47.6% cov at 2.7% risk (97.3% prec., 3/110 err)**. **Qwen3.5 4B (local, thinking off, `k = 5`, free, 4.2 s/call):** scored mean 89.6/100 (majority **94**: minor 21, moderate 23, severe 25, repaired 25; **0/68 unanimous errors on scored 100**), **but** only **2/25** majority on `same` redraws (over-calls "worse"); on all 125, `5/5` cuts risk from 23.2% to **6.8%** at 59.2% cov (still above 5% risk) | plan.md "Test 5 rules"; `results/test5/summary.md` |
| 2026-12-01 | **Test 4: a change map and zoom hints for Luna (high, Dallas, 1 run per arm)**: no arm clearly beats Test 3b's 91 | right of 100 (minor): A0 91 (18); A1 aligned 92 (19); A2 close-ups of the regions above T 90 (17); **A4 aligned + 2x2 zoom grid 93 (20)**. Moderate 24, severe 25, repaired 24 in every arm. Paired vs A0: A1 +1 (0 to +3), A2 -1 (-3 to 0), A4 +2 (-2 to +6). Answered "worse" on the 25 "same" redraws: 4, 5, 4, 7. A2 sent close-ups on only 9 of 125 pairs (T = 0.79, set on the "same" pairs; none on minor), so it is A1 plus noise: on its 116 identical requests Luna's verdict differed on 8. Ladder, share "worse" A0 / A4: alpha 0.15 0.20 / 0.32, 0.30 0.36 / 0.36, 0.50 0.68 / 0.76, severe 1.00 / 1.00. Change map alone, AUROC vs "same" (raw top area): minor 0.53, moderate 0.79, severe 0.94, repaired 0.89. 48 of 125 alignments fell back (severe 18, repaired 17). $0.35 | plan.md "Test 4 rules" and its amendment; `results/test4/summary.md` |
| 2026-12-01 | **Test 3b: describe-then-compare prompt, Luna high, Dallas, 1 run** (old photo enlarged to the new one's size, `detail: high`) | **91/100** (minor 18, moderate 24, severe 25, repaired 24) vs Test 3's prompt 79/80/79. On the 25 "same" pairs (check only): 20 same, 4 worse, 1 repaired. 2,420 tokens in, 477 out (335 reasoning), 6.7 s, $0.060 for 125. The prompt, the enlarging and the detail setting changed together, so their parts are not separated. | `results/test3b/` |
| 2026-12-01 | Reasoning check: Qwen 4B with thinking off on the same 100 Dallas pairs (extra, after the rules) | **71** (minor 15, moderate 16, severe 22, repaired 18), 125 tokens out, 7.8 s; thinking on 74 (minor 9, repaired 25), 3,800 tokens out, 31.6 s. Thinking moves errors (fewer minor catches, more repairs right) more than it adds; Luna high vs default +1.3 | `results/test3/`, `research_reasoning.md` |
| 2026-12-01 | Test 3: Luna on Dallas with the report's deficiency text | high reasoning 79, 80, 79 of 100 (minor 11–13/25, moderate 19–20, severe 24–25, repaired 23); default reasoning 78; **Qwen3.5 4B (thinking, local, free) 74** (minor 9, moderate 18, severe 22, repaired 25/25), 31.6 s per answer. Luna high gave the same answer in all 3 runs on 94 of 100 pairs. Misses are "same", with reasons that compare the new photo with the report text, not the old photo. About $0.03 per Luna run of 100. | `results/test3/` |
| 2026-12-01 | New verdict prompt (system message, photo labels, item rating and description, "look closely", reason first) on 5 Meridian items, Luna | minor 4/5, moderate 5/5, severe 5/5, repaired 3/5 (old prompt: 2, 5, 5, 3). More false "worse" on same (2 of 5). | `runs/severity_luna/answers2.json` |
| 2026-12-01 | Same, Qwen 4B with thinking | 14/27; lost an image once; swapped old and new twice | `runs/severity_luna/answers2.json` |
| 2026-12-01 | Revised generic prompt, Qwen 4B with thinking, 10 aligned+mild pairs × 3 runs | 8, 9, 9 of 10 (old prompt 6, 6, 3; Luna 9, 10, 10); 9 of 10 pairs answered the same in all 3 runs | `runs/prompt_check/answers2.json` |
| 2026-12-01 | Repairs are the weak spot for every model | the misses are mostly refreshes (repaint, resurfacing) read as "same"; "ignore colour and light" makes it worse | `runs/severity_luna/` |
| 2026-12-01 | Local verdicts, thinking off (Test 2 rules) | Qwen 4B 34.5%, Gemma 12B 6.5% (it lost an image), Luna 79.4%, always "same" 33.8% | `results/test2_*` |
| 2026-11-30 | Test 2, Luna, 3 runs, 9 sets | verdict 79.4%; same 88.0%, worse 93.4%, repaired 56.7%; all 3 runs agree 88.3%; wrong photo noticed 34.6%; $0.0057 and about 111 s per 26-item report | `results/test2/` |

## App

| Date | Finding | Numbers | Source |
|---|---|---|---|
| 2026-12-01 | Updated PDF | Meridian, 24 approved photos at 52 places: 10.5 MB (original 7.7 MB); no pixel changed outside the photo areas | plan.md "Report page round 2: done" |
