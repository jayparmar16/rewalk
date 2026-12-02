# Test 4: a classic-vision change map to guide Luna

Rules: plan.md, "Test 4 rules" and its "Amendment (2026-12-01 ...)" (raw-score regions above T; arm A3 replaced by A4, a zoom grid). 100 scored Dallas pairs (minor, moderate, severe, repaired) plus the 25 "same" pairs as a check only. 95% ranges are from resampling the 25 photos (2000 draws, seed 0). The free parts (maps, AUROC, ladder images) make no API call.

## Alignment (LightGlue + DISK, RANSAC homography; fewer than 15 inliers or a degenerate warp falls back to the enlarged photo)

| category | pairs | homography used | fallback | inliers: median (min-max) | warped area covers (min) |
|---|---|---|---|---|---|
| same | 25 | 22 | 3 | 219 (0-707) | 0.76 |
| minor | 25 | 23 | 2 | 262 (5-886) | 0.81 |
| moderate | 25 | 17 | 8 | 55 (5-838) | 0.91 |
| severe | 25 | 7 | 18 | 6 (0-364) | 0.99 |
| repaired | 25 | 8 | 17 | 8 (0-449) | 0.93 |
| all | 125 | 77 | 48 | 55 (0-886) | 0.76 |

All 125 pairs: 77 used the homography, 48 fell back. Developer choices the rules leave open: RANSAC distance 4 px; "degenerate" = a folded or mirrored warp, or one that covers under 60% of the new frame.

## Regions: T = 0.7865

T is the 95th percentile, over the 25 "same" pairs, of each pair's highest raw patch score. It is set on those check-only pairs, so about 1 to 2 of the 25 "same" pairs get a region by construction. A region is a connected area with raw score above T, at least 2 x 2 patches, padded 15%, top 3 by mean raw score; a pair with no region gets no close-ups in A2 (it is the same request as A1).

| category | pairs with a region | regions per pair (mean) |
|---|---|---|
| same | 0/25 | 0.00 |
| minor | 0/25 | 0.00 |
| moderate | 2/25 | 0.16 |
| severe | 4/25 | 0.16 |
| repaired | 3/25 | 0.16 |

## Vision-only baseline: the change map as a detector (no model)

AUROC of each category against the 25 "same" pairs (0.5 = chance). "Raw top area": the unscaled mean of 1 - cosine over the top area of the first rule (the 0-1 scaled map above its 90th percentile). "Highest raw patch": the number T is made from. "Scaled": the 0-1 scaling per pair, which measures how peaked a map is, not how big the change is.

| against same | raw top area (95%) | highest raw patch (95%) | scaled (95%) |
|---|---|---|---|
| minor | 0.53 (0.43-0.62) | 0.62 (0.50-0.73) | 0.44 (0.28-0.58) |
| moderate | 0.79 (0.69-0.90) | 0.79 (0.67-0.90) | 0.69 (0.55-0.82) |
| severe | 0.94 (0.86-0.99) | 0.89 (0.76-0.98) | 0.94 (0.85-0.99) |
| repaired | 0.89 (0.79-0.97) | 0.85 (0.72-0.95) | 0.87 (0.77-0.96) |

Mean score by category:

| category | raw top area | highest raw patch | whole map, raw | scaled top area |
|---|---|---|---|---|
| same | 0.422 | 0.548 | 0.231 | 0.745 |
| minor | 0.428 | 0.586 | 0.232 | 0.707 |
| moderate | 0.553 | 0.685 | 0.320 | 0.784 |
| severe | 0.660 | 0.758 | 0.438 | 0.853 |
| repaired | 0.611 | 0.713 | 0.386 | 0.834 |

Where the regions fall (a rough check). The edit mask is the change map between the "same" photo and the edit, above its 80th percentile (20% of patches by construction, so a random patch is inside it 20% of the time). The score is the share of a region's patches inside the mask, over the pairs that have a region.

| edit | pairs with a region | area 1 in mask | top 3 areas in mask |
|---|---|---|---|
| minor | 0/25 | - | - |
| moderate | 2/25 | 0.41 | 0.39 |
| severe | 4/25 | 0.75 | 0.75 |

## What the figures show (looked at by eye, 2026-12-01; figures/strip_<category>.png with 3 photos each: p046_1, p020_1, p041_1; figures/minor_vs_same.png)

- **The raw map on one fixed scale (0 to 0.8)** shows real structure on the larger edits: the heat follows the cracked and spalled concrete, the rust and the drips on severe and moderate pairs. On minor pairs it is weak and scattered; on the "same" redraws it is weak and diffuse.
- **Minor pairs Test 3b missed** (minor_vs_same.png, 4 photos): the highest raw patch is 0.60 to 0.70 on the minor edit against 0.39 to 0.59 on its "same" redraw, and by eye the hottest spot sits at or next to the new damage in all 4. So the raw score does lean the right way, but only a little.
- **T is high.** The highest patch of 5% of the "same" redraws is already large, so T is above the highest patch of every minor and severe pair shown here (0.54 to 0.76). Few pairs get a region at all (see the table above), so A2 sends close-ups only for a few moderate, severe and repaired pairs, and no minor pair; for every other pair A2 is the A1 request. That is what the amended rule gives; no change was made after seeing this.
- **Alignment:** with fewer than 15 matches (most severe and repaired pairs) the map compares the enlarged photo with the redraw unaligned, and the redraw is often shifted or zoomed by tens of pixels even for "same", so part of the heat there is misalignment, not damage.
- **Ladder images** (checked on two photos): the severe edit fades in as expected; where the severe edit also changed the shape of the item (the column), the blend shows faint double edges.

## The arms (Luna, high reasoning, high detail, one run each)

A0 is Test 3b as cached (Photo 1 enlarged, not aligned). A1: aligned. A2: aligned + close-ups of the regions above T. A4: aligned + a 2 x 2 zoom grid (no change map).

| arm | minor | moderate | severe | repaired | all 100 | vs A0 (paired, 95%) | "same" photos: worse / repaired / same / cant_tell |
|---|---|---|---|---|---|---|---|
| A0 | 18/25 (13-22) | 24/25 (22-25) | 25/25 (25-25) | 24/25 (22-25) | **91/100** (85-96) | - | 4 / 1 / 20 / 0 |
| A1 | 19/25 (15-23) | 24/25 (22-25) | 25/25 (25-25) | 24/25 (22-25) | **92/100** (86-97) | +1 (+0 to +3) | 5 / 1 / 19 / 0 |
| A2 | 17/25 (12-21) | 24/25 (22-25) | 25/25 (25-25) | 24/25 (22-25) | **90/100** (84-95) | -1 (-3 to +0) | 4 / 1 / 20 / 0 |
| A4 | 20/25 (16-23) | 24/25 (22-25) | 25/25 (25-25) | 24/25 (22-25) | **93/100** (89-97) | +2 (-2 to +6) | 7 / 1 / 17 / 0 |

- **A0:** 125 answers (125 valid), 2420 tokens in and 477 out per answer, 6.7 s per answer, $0.0005 per answer, $0.060 in all.
- **A1:** 125 answers (125 valid), 2420 tokens in and 440 out per answer, 7.1 s per answer, $0.0005 per answer, $0.058 in all.
- **A2:** 125 answers (125 valid), 2466 tokens in and 435 out per answer, 7.2 s per answer, $0.0005 per answer, $0.058 in all.
- **A4:** 125 answers (124 valid), 6790 tokens in and 515 out per answer, 8.3 s per answer, $0.0009 per answer, $0.117 in all.

Luna's own run-to-run noise: A2 sent exactly the A1 request on 116 of 125 pairs (no region above T). On those, A1 and A2 gave a different verdict on 8 pairs (p021_2|minor, p026_2|minor, p027_1|same, p041_1|same, p042_1|minor, p044_2|same, p047_1|same, p048_1|same). So differences of a few answers between arms are within what one repeat of the same request gives.

Alignment fallbacks (all arms use the same maps): 48 of 125 pairs. Luna spend for Test 4 in the cache: $0.349 (cap $2.00); a 5-call A2 smoke test with the first rules ($0.004) was made earlier and discarded.

Best arm by the rule (most right on the 100, a tie to the simpler A1 < A2 < A4): **A4**.

- **ladder, A0:** 75 answers, 2420 tokens in and 597 out per answer, 9.0 s, $0.041 in all.
- **ladder, A4:** 75 answers, 6846 tokens in and 653 out per answer, 9.9 s, $0.076 in all.

## Severity ladder: share answered "worse" (expected: worse; "same" is the false-alarm rate)

| arm | same | alpha 0.15 | alpha 0.30 | alpha 0.50 | severe |
|---|---|---|---|---|---|
| A0 | 0.16 (0.04-0.32) | 0.20 (0.04-0.36) | 0.36 (0.16-0.56) | 0.68 (0.48-0.84) | 1.00 (1.00-1.00) |
| A4 | 0.28 (0.12-0.48) | 0.32 (0.16-0.52) | 0.36 (0.20-0.56) | 0.76 (0.60-0.92) | 1.00 (1.00-1.00) |

Minor and moderate (the AI's own small edits), share answered "worse", per arm: A0 0.72 and 0.96; A1 0.76 and 0.96; A2 0.68 and 0.96; A4 0.80 and 0.96.

## Every miss on minor (answer other than "worse"), with Luna's differences text

| arm | photo | answer | Luna's differences |
|---|---|---|---|
| A0 | p026_2 | repaired | The broad dark patch visible in Photo 1 appears gone or substantially reduced in Photo 2. No new or enlarged damage is evident. |
| A0 | p029_2 | same | No visible change in damage or condition between the photos. |
| A0 | p042_1 | same | The damage appears unchanged in location and extent. No clear new spalling, growth, or repair is visible. |
| A0 | p042_2 | same | No clear change in the extent of the spalling or exposed reinforcement; differences appear limited to framing and lighting. |
| A0 | p044_1 | same | The extent and location of the visible pooling appear essentially unchanged; no clear new or enlarged damage, or evidence of repair, is visible. |
| A0 | p044_3 | same | No visible change in the extent or amount of efflorescence or staining. |
| A0 | p046_2 | same | The visible cracks and staining appear in the same locations and to a similar extent. No clear new, enlarged, or repaired damage is evident. |
| A1 | p026_2 | repaired | The localized dark stain/worn patch in Photo 1 appears to be gone or substantially reduced in Photo 2. No clear new damage is visible. |
| A1 | p029_2 | same | The heaters, their supports, and the visible piping appear unchanged; no new, increased, or repaired damage is evident. |
| A1 | p042_2 | same | No discernible change in the extent of spalling or exposed reinforcement. |
| A1 | p044_1 | same | The extent and location of the visible standing water appear broadly unchanged; no clear new or removed damage is visible. |
| A1 | p044_3 | same | No clear change in the staining or efflorescence; the affected areas appear similar in extent and location. |
| A1 | p046_2 | same | The visible cracks and staining appear to have the same locations and extent in both photos. No clear new, enlarged, or repaired damage is apparent. |
| A2 | p021_2 | same | The pattern and overall extent of the dark, damaged areas appear broadly similar. No clear new damage, growth, or completed repair is visible. |
| A2 | p026_2 | same | The broad darker area visible in Photo 1 is less distinct in Photo 2, but the carpet's overall condition and wear appear similar. No clear new, enlarged, or repaired damage is visible. |
| A2 | p029_2 | same | No visible change in the pallet supports, exposed piping, or condition of the heaters. |
| A2 | p042_1 | same | No clear change in the location, size, or extent of the spalling is visible. |
| A2 | p042_2 | same | No clear change in the extent of spalling or exposed reinforcement is visible. |
| A2 | p044_1 | same | The extent and location of the standing water appear substantially unchanged; no clear new, increased, or removed damage is visible. |
| A2 | p044_3 | same | No clear change in the extent or amount of efflorescence is visible; the deposits appear materially unchanged. |
| A2 | p046_2 | same | The visible cracks and moisture-related staining appear unchanged in location and extent. No clear new, enlarged, or repaired damage is evident. |
| A4 | p026_2 | same | No clear change in the carpet damage is visible; the differences in apparent darkness are consistent with lighting or image conditions. |
| A4 | p029_2 | same | No visible change in the pallet supports or pipe insulation; the deficiencies appear unchanged. |
| A4 | p044_1 | same | The wet areas, pools, and tire-track streaks are present in both photos and appear comparable in extent. No clear new, enlarged, or repaired damage is visible; differences in reflections and the exact shapes of the water patches are not conclusive. |
| A4 | p044_3 | same | The staining and efflorescence patterns, including their extent along the seams and at the wall base, appear unchanged. No clear new, enlarged, or repaired damage is visible. |
| A4 | p046_2 | same | No clear change in the amount or extent of damage is visible; the wall staining and cracking and the walkway defects appear similar in both photos. |

