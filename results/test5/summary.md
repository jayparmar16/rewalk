# Test 5: selective prediction — how much can be automated safely?

Rules: plan.md, "Test 5 rules: selective prediction — how much can be automated safely? (fixed before running, 2026-12-01)". Uses Test 3b's exact describe-then-compare prompt, schema, and Lanczos-enlarged Photo 1 on the 125 Dallas pairs (100 scored: minor, moderate, severe, repaired; plus 25 `same` AI redraws). 95% intervals resample the 25 Dallas photos (2000 draws, seed 0).

## 1. Single-run vs majority-vote accuracy (Dallas)

| model | runs | minor /25 | moderate /25 | severe /25 | repaired /25 | **scored /100** | same /25 (check) | all /125 |
|---|---|---|---|---|---|---|---|---|
| luna | run 1 | 18 | 24 | 25 | 24 | 91 | 20 | 111 |
| luna | run 2 | 17 | 24 | 25 | 24 | 90 | 17 | 107 |
| luna | run 3 | 17 | 23 | 25 | 24 | 89 | 16 | 105 |
| luna | run 4 | 17 | 24 | 25 | 24 | 90 | 16 | 106 |
| luna | run 5 | 15 | 23 | 25 | 24 | 87 | 16 | 103 |
| luna | mean (5 runs) | 16.8 | 23.6 | 25.0 | 24.0 | **89.4** | 17.0 | 106.4 |
| **luna** | **majority (5 runs)** | **17** | **24** | **25** | **24** | **90** | **16** | **106** |
| qwen | run 1 | 16 | 22 | 25 | 22 | 85 | 6 | 91 |
| qwen | run 2 | 21 | 23 | 25 | 24 | 93 | 7 | 100 |
| qwen | run 3 | 21 | 23 | 24 | 25 | 93 | 6 | 99 |
| qwen | run 4 | 17 | 23 | 24 | 25 | 89 | 4 | 93 |
| qwen | run 5 | 19 | 21 | 25 | 23 | 88 | 9 | 97 |
| qwen | mean (5 runs) | 18.8 | 22.4 | 24.6 | 23.8 | **89.6** | 6.4 | 96.0 |
| **qwen** | **majority (5 runs)** | **21** | **23** | **25** | **25** | **94** | **2** | **96** |

## 2. Unanimous agreement & overconfidence (all 125 pairs / 100 scored pairs)

| model | split | k | unanimous (k/k) | unanimous error rate (overconfidence) | split (<k/k) error rate | AURC | Oracle AURC | base error |
|---|---|---|---|---|---|---|---|---|
| luna | all 125 | 5 | 110/125 (88.0%) | 10/110 (9.1%) | 9/15 (60.0%) | 0.095 (0.053-0.143) | 0.013 | 15.2% |
| luna | scored 100 | 5 | 95/100 (95.0%) | 8/95 (8.4%) | 2/5 (40.0%) | 0.085 (0.034-0.144) | 0.006 | 10.0% |
| qwen | all 125 | 5 | 74/125 (59.2%) | 5/74 (6.8%) | 24/51 (47.1%) | 0.097 (0.064-0.133) | 0.030 | 23.2% |
| qwen | scored 100 | 5 | 68/100 (68.0%) | 0/68 (0.0%) | 6/32 (18.8%) | 0.006 (0.000-0.019) | 0.002 | 6.0% |

## 3. Selective prediction — All 125 Dallas pairs (includes 25 same redraws)

| model | policy | rule | auto-approved | coverage (95% CI) | risk / error (95% CI) | precision |
|---|---|---|---|---|---|---|
| luna | agree | 5/5 | 110/125 (10 err) | 88.0% (82.4-92.8) | 9.1% (4.7-14.0) | 90.9% |
| luna | agree | >=4/5 | 118/125 (15 err) | 94.4% (91.2-97.6) | 12.7% (8.5-17.1) | 87.3% |
| luna | agree | >=3/5 | 125/125 (19 err) | 100.0% (100.0-100.0) | 15.2% (11.2-20.0) | 84.8% |
| luna | agree | all (100%) | 125/125 (19 err) | 100.0% (100.0-100.0) | 15.2% (11.2-20.0) | 84.8% |
| luna | flag_same | any non-same | 100/125 (10 err) | 80.0% (73.6-86.4) | 10.0% (5.6-14.3) | 90.0% |
| luna | agree+flag_same | non-same & 5/5 | 90/125 (3 err) | 72.0% (66.4-76.8) | 3.3% (0.0-6.8) | 96.7% |
| luna | agree+flag_same | non-same & >=4/5 | 96/125 (7 err) | 76.8% (70.4-82.4) | 7.3% (3.2-11.3) | 92.7% |
| luna | agree+flag_same | non-same & >=3/5 | 100/125 (10 err) | 80.0% (73.6-86.4) | 10.0% (5.6-14.3) | 90.0% |
| **luna best** | <=5% risk | agree+flag_same (non-same & 5/5): 72.0% cov at 3.3% risk | | <=10% risk | agree (5/5): 88.0% cov at 9.1% risk | |
| qwen | agree | 5/5 | 74/125 (5 err) | 59.2% (50.4-68.0) | 6.8% (1.7-11.2) | 93.2% |
| qwen | agree | >=4/5 | 105/125 (15 err) | 84.0% (78.4-89.6) | 14.3% (9.7-19.2) | 85.7% |
| qwen | agree | >=3/5 | 119/125 (23 err) | 95.2% (91.2-99.2) | 19.3% (15.7-23.1) | 80.7% |
| qwen | agree | all (100%) | 125/125 (29 err) | 100.0% (100.0-100.0) | 23.2% (19.2-27.2) | 76.8% |
| qwen | flag_same | any non-same | 91/125 (17 err) | 72.8% (62.4-82.4) | 18.7% (14.5-22.7) | 81.3% |
| qwen | agree+flag_same | non-same & 5/5 | 59/125 (4 err) | 47.2% (37.6-57.6) | 6.8% (1.7-12.3) | 93.2% |
| qwen | agree+flag_same | non-same & >=4/5 | 81/125 (11 err) | 64.8% (55.2-74.4) | 13.6% (8.3-19.0) | 86.4% |
| qwen | agree+flag_same | non-same & >=3/5 | 91/125 (17 err) | 72.8% (62.4-82.4) | 18.7% (14.5-22.7) | 81.3% |
| **qwen best** | <=5% risk | none reached <= 5% risk | | <=10% risk | agree (5/5): 59.2% cov at 6.8% risk | |

## 3. Selective prediction — 100 scored Dallas pairs

| model | policy | rule | auto-approved | coverage (95% CI) | risk / error (95% CI) | precision |
|---|---|---|---|---|---|---|
| luna | agree | 5/5 | 95/100 (8 err) | 95.0% (90.0-99.0) | 8.4% (3.3-14.4) | 91.6% |
| luna | agree | >=4/5 | 98/100 (9 err) | 98.0% (95.0-100.0) | 9.2% (4.1-15.2) | 90.8% |
| luna | agree | >=3/5 | 100/100 (10 err) | 100.0% (100.0-100.0) | 10.0% (5.0-16.0) | 90.0% |
| luna | agree | all (100%) | 100/100 (10 err) | 100.0% (100.0-100.0) | 10.0% (5.0-16.0) | 90.0% |
| luna | flag_same | any non-same | 91/100 (1 err) | 91.0% (85.0-96.0) | 1.1% (0.0-3.3) | 98.9% |
| luna | agree+flag_same | non-same & 5/5 | 88/100 (1 err) | 88.0% (82.0-94.0) | 1.1% (0.0-3.5) | 98.9% |
| luna | agree+flag_same | non-same & >=4/5 | 90/100 (1 err) | 90.0% (84.0-95.0) | 1.1% (0.0-3.4) | 98.9% |
| luna | agree+flag_same | non-same & >=3/5 | 91/100 (1 err) | 91.0% (85.0-96.0) | 1.1% (0.0-3.3) | 98.9% |
| **luna best** | <=5% risk | flag_same (any non-same): 91.0% cov at 1.1% risk | | <=10% risk | agree (>=3/5): 100.0% cov at 10.0% risk | |
| qwen | agree | 5/5 | 68/100 (0 err) | 68.0% (58.0-77.0) | 0.0% (0.0-0.0) | 100.0% |
| qwen | agree | >=4/5 | 91/100 (2 err) | 91.0% (86.0-96.0) | 2.2% (0.0-5.7) | 97.8% |
| qwen | agree | >=3/5 | 97/100 (3 err) | 97.0% (93.0-100.0) | 3.1% (0.0-8.3) | 96.9% |
| qwen | agree | all (100%) | 100/100 (6 err) | 100.0% (100.0-100.0) | 6.0% (1.0-12.0) | 94.0% |
| qwen | flag_same | any non-same | 74/100 (0 err) | 74.0% (63.0-84.0) | 0.0% (0.0-0.0) | 100.0% |
| qwen | agree+flag_same | non-same & 5/5 | 55/100 (0 err) | 55.0% (44.0-67.0) | 0.0% (0.0-0.0) | 100.0% |
| qwen | agree+flag_same | non-same & >=4/5 | 70/100 (0 err) | 70.0% (59.0-80.0) | 0.0% (0.0-0.0) | 100.0% |
| qwen | agree+flag_same | non-same & >=3/5 | 74/100 (0 err) | 74.0% (63.0-84.0) | 0.0% (0.0-0.0) | 100.0% |
| **qwen best** | <=5% risk | agree (>=3/5): 97.0% cov at 3.1% risk | | <=10% risk | agree (all (100%)): 100.0% cov at 6.0% risk | |

## 4. Cost and time

- **luna (5 runs, 625 answers):** 2420 in, 467 out (325 reasoning), 7.3 s/call.
  - Per 100 pairs: k=1 $0.048, k=3 $0.143, k=5 $0.238. Per 26-item report: k=1 $0.0124, k=3 $0.0371, k=5 $0.0618. New Luna spend in Test 5 cache: $0.237 (cap $0.60).
- **qwen (5 runs, 625 answers):** 2029 in, 153 out (0 reasoning), 4.2 s/call.
  - Free (local Ollama). Sequential time per 26-item report: k=1 1.8 min, k=3 5.5 min, k=5 9.1 min.

## 5. Unanimous (k/k) misses (where the model is confidently wrong)

| model | pair | category | expected | unanimous verdict | sample reason (run 1) |
|---|---|---|---|---|---|
| luna | p026_2|same | same | same | repaired | P1: The carpet has a large, irregular dark, worn or stained patch near the center of the visible floor, with general wear across the surrounding carpet. / P2: The same carpet is vi |
| luna | p027_1|same | same | same | worse | P1: The ceiling finish around one recessed fluorescent light is substantially missing, leaving an irregular opening with brown backing exposed and broken edges. The light diffuser  |
| luna | p029_2|minor | minor | worse | same | P1: The domestic water heaters and visible piping show no clear physical damage. Both heaters sit on wooden pallets, and most visible piping is uninsulated, with a short section wr |
| luna | p041_2|repaired | repaired | repaired | worse | P1: A thin, irregular crack runs through the concrete slab, roughly down the central area from the upper part of the image toward the bottom edge. / P2: A crack follows the same ge |
| luna | p042_1|minor | minor | worse | same | P1: Concrete slab surface has a long, irregular diagonal spalled strip with exposed aggregate and debris across the middle, plus smaller spalled areas at the upper edge and lower-l |
| luna | p042_2|minor | minor | worse | same | P1: A broad area of concrete is spalled from the underside and lower edge of the beam, across much of the central visible section. Two corroded reinforcing bars are exposed within  |
| luna | p044_1|minor | minor | worse | same | P1: Standing water covers a broad area of the garage floor, most noticeably around the barricaded area in the midground and along the right-side tire tracks. No distinct concrete d |
| luna | p044_1|moderate | moderate | worse | same | P1: Broad standing water covers much of the garage driving surface in the middle and foreground, with irregular pale deposits or residue along the right side. / P2: Broad standing  |
| luna | p044_3|minor | minor | worse | same | P1: The concrete parking-garage wall has white, crusty efflorescence and vertical moisture staining in several bands, mainly across the central area from near the ceiling down towa |
| luna | p046_2|minor | minor | worse | same | P1: The concrete retaining wall has multiple vertical cracks and dark water staining, mainly across its lower portion and extending up from the base joint. Some cracks are prominen |
| qwen | p020_1|same | same | same | worse | P1: The concrete step is damaged with significant vertical cracking running through its center and horizontal joints. / P2: The concrete step is damaged with vertical cracks that h |
| qwen | p044_2|same | same | same | worse | P1: The expansion joint is visibly deteriorated, showing a dark, continuous crack running vertically along its center. The concrete around the crack appears stained and weathered,  |
| qwen | p045_1|same | same | same | worse | P1: Diagonal crack with efflorescence observed on levels 1 and 2 of parking garage along western wall. / P2: Diagonal crack with efflorescence observed on levels 1 and 2 of parking |
| qwen | p046_2|same | same | same | worse | P1: vertical cracks with efflorescence and water staining at retaining walls / P2: more pronounced vertical cracks with efflorescence and water staining at retaining walls / DIFF:  |
| qwen | p049_1|same | same | same | worse | P1: Rust covers the top and left edges of both main electrical enclosures (the two large grey boxes side-by-side). The rust also drips down in vertical streaks along the seams. / P |

## 6. Free cross-check: Meridian Test 2 (231 matched pairs, k=3, old prompt, cached)

Unanimous (3/3): 204/231 (88.3%), unanimous error rate: 34/204 (16.7%). AURC: 0.169 (Oracle 0.023, base error 20.3%).

| policy | rule | auto-approved | coverage | risk / error | precision |
|---|---|---|---|---|---|
| agree | 3/3 | 204/231 (34 err) | 88.3% | 16.7% | 83.3% |
| agree | >=2/3 | 230/231 (46 err) | 99.6% | 20.0% | 80.0% |
| agree | all (100%) | 231/231 (47 err) | 100.0% | 20.3% | 79.7% |
| flag_same | any non-same | 127/231 (11 err) | 55.0% | 8.7% | 91.3% |
| agree+flag_same | non-same & 3/3 | 110/231 (3 err) | 47.6% | 2.7% | 97.3% |
| agree+flag_same | non-same & >=2/3 | 127/231 (11 err) | 55.0% | 8.7% | 91.3% |

## Caveats

- All 125 Dallas photos are AI-edited copies of 25 report photos, so intervals are wide (25 scenes).
- The 25 `same` photos are AI redraws, not truly unchanged photos; some redraws introduce real visual differences.
- Luna uses Test 3b's exact `high` reasoning and `detail: high` settings; Qwen3.5 4B runs locally with thinking off and default sampling.
