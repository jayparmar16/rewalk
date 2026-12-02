# Test 5: selective prediction — how much can be automated safely?

Rules: plan.md, "Test 5 rules: selective prediction — how much can be automated safely?". Uses Test 3b's exact describe-then-compare prompt, schema, and Lanczos-enlarged Photo 1 on the 100 Dallas pairs (25 report photos x minor, moderate, severe, repaired). 95% intervals resample the 25 Dallas photos (2000 draws, seed 0).

## 1. Single-run vs majority-vote accuracy (100 Dallas pairs)

| model | runs | minor /25 | moderate /25 | severe /25 | repaired /25 | **total /100** |
|---|---|---|---|---|---|---|
| luna | run 1 | 18 | 24 | 25 | 24 | 91 |
| luna | run 2 | 17 | 24 | 25 | 24 | 90 |
| luna | run 3 | 17 | 23 | 25 | 24 | 89 |
| luna | run 4 | 17 | 24 | 25 | 24 | 90 |
| luna | run 5 | 15 | 23 | 25 | 24 | 87 |
| luna | mean (5 runs) | 16.8 | 23.6 | 25.0 | 24.0 | **89.4** |
| **luna** | **majority (5 runs)** | **17** | **24** | **25** | **24** | **90** |
| qwen | run 1 | 16 | 22 | 25 | 22 | 85 |
| qwen | run 2 | 21 | 23 | 25 | 24 | 93 |
| qwen | run 3 | 21 | 23 | 24 | 25 | 93 |
| qwen | run 4 | 17 | 23 | 24 | 25 | 89 |
| qwen | run 5 | 19 | 21 | 25 | 23 | 88 |
| qwen | mean (5 runs) | 18.8 | 22.4 | 24.6 | 23.8 | **89.6** |
| **qwen** | **majority (5 runs)** | **21** | **23** | **25** | **25** | **94** |

## 2. Unanimous agreement & overconfidence (100 Dallas pairs)

| model | k | unanimous (k/k) | unanimous error rate (overconfidence) | split (<k/k) error rate | AURC (95% CI) | Oracle AURC | base error |
|---|---|---|---|---|---|---|---|
| luna | 5 | 95/100 (95.0%) | 8/95 (8.4%) | 2/5 (40.0%) | 0.085 (0.034-0.144) | 0.006 | 10.0% |
| qwen | 5 | 68/100 (68.0%) | 0/68 (0.0%) | 6/32 (18.8%) | 0.006 (0.000-0.019) | 0.002 | 6.0% |

## 3. Selective prediction (100 Dallas pairs)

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

- **luna (5 runs, 500 answers):** 2420 in, 431 out (288 reasoning), 6.9 s/call.
  - Per 100 pairs: k=1 $0.046, k=3 $0.137, k=5 $0.229. Per 26-item report: k=1 $0.0119, k=3 $0.0357, k=5 $0.0595. New Luna spend on the 100 pairs: $0.182 (cap $0.60).
- **qwen (5 runs, 500 answers):** 2029 in, 153 out (0 reasoning), 4.2 s/call.
  - Free (local Ollama). Sequential time per 26-item report: k=1 1.8 min, k=3 5.4 min, k=5 9.1 min.

## 5. Unanimous (k/k) misses (where the model is confidently wrong)

| model | pair | category | expected | unanimous verdict | sample reason (run 1) |
|---|---|---|---|---|---|
| luna | p029_2|minor | minor | worse | same | P1: The domestic water heaters and visible piping show no clear physical damage. Both heaters sit on wooden pallets, and most visible piping is uninsulated, with a short section wr |
| luna | p041_2|repaired | repaired | repaired | worse | P1: A thin, irregular crack runs through the concrete slab, roughly down the central area from the upper part of the image toward the bottom edge. / P2: A crack follows the same ge |
| luna | p042_1|minor | minor | worse | same | P1: Concrete slab surface has a long, irregular diagonal spalled strip with exposed aggregate and debris across the middle, plus smaller spalled areas at the upper edge and lower-l |
| luna | p042_2|minor | minor | worse | same | P1: A broad area of concrete is spalled from the underside and lower edge of the beam, across much of the central visible section. Two corroded reinforcing bars are exposed within  |
| luna | p044_1|minor | minor | worse | same | P1: Standing water covers a broad area of the garage floor, most noticeably around the barricaded area in the midground and along the right-side tire tracks. No distinct concrete d |
| luna | p044_1|moderate | moderate | worse | same | P1: Broad standing water covers much of the garage driving surface in the middle and foreground, with irregular pale deposits or residue along the right side. / P2: Broad standing  |
| luna | p044_3|minor | minor | worse | same | P1: The concrete parking-garage wall has white, crusty efflorescence and vertical moisture staining in several bands, mainly across the central area from near the ceiling down towa |
| luna | p046_2|minor | minor | worse | same | P1: The concrete retaining wall has multiple vertical cracks and dark water staining, mainly across its lower portion and extending up from the base joint. Some cracks are prominen |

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

- All 100 Dallas photos are AI-edited copies of 25 report photos, so intervals are wide (25 scenes).
- All 100 Dallas pairs have a true change (75 worse, 25 repaired), so false alarms on unchanged photos are not measured on Dallas.
- Luna uses Test 3b's exact `high` reasoning and `detail: high` settings; Qwen3.5 4B runs locally with thinking off and default sampling.
