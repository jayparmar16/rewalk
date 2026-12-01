# Test 1f results

Rules: plan.md, "Test 1f rules: a fairer cutoff for MegaLoc's #1 (fixed before running, 2026-12-01)". Made by `scripts/test1f.py`. No API call, no Ollama. The new photos are AI-edited copies of the report photos, which are likely easier to match than field photos. Tests 1 to 1e (`results/test1` to `results/test1e`) are unchanged.

- Galleries as in Test 1b: **Meridian** = 225 photos, **Meridian + distractors** = 926 photos (decides). MegaLoc vectors come from Test 1b's cache.
- **Own report left out:** a negative is matched against the gallery without any photo of its own report (the 8 distractor PDFs; Meridian is not a source of negatives, so the Meridian gallery is not affected), and without any photo that is the same picture as it (hash, or 32x24 correlation above 0.95; Test 1b's twin removal of the 20 calibration negatives stays). Photos left out per negative on the distractor gallery: own report 38 to 220; the same picture in another report: 0 photos in all, for 0 of the 60 negatives.
- Calibration: 84 set_1 photos + the same 20 negatives (own report left out), the Test 1 rule once per gallery. Scored: 162 photos (108 mild+hard, 6 decoys) plus 40 new negatives (`random.Random(1).sample` of Test 1's pool minus the 20; `new_negatives.txt`). The new negatives set no cutoff.
- Intervals are 95% bootstrap intervals over scenes (the 26 report items; each decoy its own unit), 2000 draws, seed 0. They are wide: the 156 real photos are 26 scenes.

## Check against Test 1b (own report left out OFF, the same 20 negatives)

| gallery | cutoff (Test 1b) | cutoff here | right on mild+hard (Test 1b) | right here | scored photos that differ from Test 1b's per_photo.csv |
|---|---|---|---|---|---|
| Meridian | 0.1889 | 0.1889 | 105/108 | 105/108 | 0 |
| Meridian + distractors | 0.2801 | 0.2801 | 97/108 | 97/108 | 0 |

This check passes: the code reproduces Test 1b.

## Cutoffs

| gallery | Test 1b (own report allowed) | new (own report left out) |
|---|---|---|
| Meridian | 0.1889 | 0.1889 |
| Meridian + distractors | 0.2801 | 0.2011 |

The 20 calibration negatives' top-1 scores on the distractor gallery, sorted:

- own report allowed (Test 1b): 0.358, 0.278, 0.266, 0.262, 0.244, 0.229, 0.204, 0.202, 0.202, 0.186, 0.160, 0.160, 0.158, 0.153, 0.138, 0.132, 0.123, 0.122, 0.109, 0.104
- own report left out: 0.266, 0.160, 0.135, 0.128, 0.123, 0.117, 0.110, 0.110, 0.109, 0.109, 0.104, 0.103, 0.102, 0.095, 0.092, 0.089, 0.082, 0.079, 0.079, 0.067

## Three cutoffs, Meridian + distractors (decides)

| cutoff | right on 108 mild+hard (95% interval) | right on all 162 | decoys matched (of 6) | new negatives matched (of 40) |
|---|---|---|---|---|
| 0.1889 (the app now) | 105/108 (97.2%); 91.2 to 100.0 | 158/162 (97.5%) | 1 of 6 | 3 of 40 |
| 0.2801 (Test 1b) | 97/108 (89.8%); 80.2 to 97.1 | 150/162 (92.6%) | 0 of 6 | 0 of 40 |
| 0.2011 (new, distractor gallery) | 104/108 (96.3%); 89.5 to 100.0 | 158/162 (97.5%) | 0 of 6 | 1 of 40 |
| Luna (Test 1b, gpt-6-luna) | 102/108 (94.4%); 89.2 to 98.3 | 153/162 (94.4%) | 4 of 6 | - |

## Three cutoffs, Meridian

| cutoff | right on 108 mild+hard (95% interval) | right on all 162 | decoys matched (of 6) | new negatives matched (of 40) |
|---|---|---|---|---|
| 0.1889 (the app now) | 105/108 (97.2%); 91.2 to 100.0 | 159/162 (98.1%) | 0 of 6 | 0 of 40 |
| 0.2801 (Test 1b) | 97/108 (89.8%); 80.2 to 97.1 | 150/162 (92.6%) | 0 of 6 | 0 of 40 |
| 0.1889 (new, this gallery) | 105/108 (97.2%); 91.2 to 100.0 | 159/162 (98.1%) | 0 of 6 | 0 of 40 |

Right on 108 and 162 count a real photo as right with the right #1 at or above the cutoff, and a decoy as right with no match. A decoy or negative that is matched is a wrong match. The first choice in Test 1b is the 0.2801 row of the distractor gallery.

Calibration photos (104, with the 20 negatives own-report-out) right at each cutoff, distractor gallery: 0.1889: 103, 0.2801: 102, 0.2011: 103. Calibration negatives matched: 0.1889: 1 of 20, 0.2801: 0 of 20, 0.2011: 1 of 20.

## The app's cutoff (decides)

Of 0.1889 and the new cutoff 0.2011 (distractor gallery), the one with more right on the 162 scored photos plus the 40 new negatives wins; a tie keeps 0.1889.

| cutoff | right on 162 | new negatives right (of 40) | total (of 202) |
|---|---|---|---|
| 0.1889 (the app now) | 158 | 37 | 195 |
| 0.2011 (new, distractor gallery) | 158 | 39 | 197 |

**Result: the new cutoff wins (197 against 195). `CUTOFF["first"]["megaloc"]` in `rewalk/match.py` changes from 0.1889 to 0.2011, in a separate commit.**

## Negatives that get matched, Meridian + distractors (4 of 60; any of the three cutoffs)

- cal `transportation_2021/key-01_1.jpeg`: score 0.2664, #1 `barrett_2021/p007_3`, matched at 0.1889, 0.2011
- new `barrett_2021/key-01_1.jpeg`: score 0.2664, #1 `transportation_2021/p007_3`, matched at 0.1889, 0.2011
- new `mpd5d_2014/B2023-01_1.jpeg`: score 0.1980, #1 `mpd4d_2014/p018_1`, matched at 0.1889
- new `one_judiciary_2014/B2032-01_1.jpeg`: score 0.1946, #1 `jh_johnson_2018/p027_1`, matched at 0.1889

## Negatives that get matched, Meridian (0 of 60; any of the three cutoffs)

- none

Contact sheet of the distractor gallery's 4 (negative on the left, its #1 on the right): `matched_negatives.png`.

## Caveats

- The test photos are AI-edited copies of 26 report photos; the cutoffs and the scored photos share scenes (the cutoff is set on set_1).
- A negative is only "no match" if its right answer is not in the gallery: with the own report out, a negative can still find the same element in another report, or the same building. These count as wrong matches by the rule.
- The new negatives are random photos of the 8 reports and include non-photos such as key maps, as in Test 1.
- The same picture can be in two reports. Negatives that are the same picture as another negative (hash, or 32x24 correlation above 0.95) and that involve a new one: `transportation_2021/key-01_1.jpeg` and `barrett_2021/key-01_1.jpeg`. The rule picks by path, so they stay in; a repeated picture counts twice.
