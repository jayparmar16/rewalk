# Test 3b: a describe-then-compare prompt for Luna (high reasoning), Dallas set

Rules: plan.md, "Test 3b rules". 1 run. The same 100 scored pairs as Test 3, plus the 25 "same" pairs as a check only.

| prompt | minor | moderate | severe | repaired | all 100 |
|---|---|---|---|---|---|
| Test 3 prompt, run 1 | 12/25 | 20/25 | 24/25 | 23/25 | 79/100 |
| Test 3 prompt, run 2 | 13/25 | 19/25 | 25/25 | 23/25 | 80/100 |
| Test 3 prompt, run 3 | 11/25 | 20/25 | 25/25 | 23/25 | 79/100 |
| **Test 3b prompt** | **18/25** | **24/25** | **25/25** | **24/25** | **91/100** |

Check only, the 25 "same" pairs (AI redraws, not truly unchanged): {'same': 20, 'worse': 4, 'repaired': 1}.

| category | worse | repaired | same | cant_tell | invalid |
|---|---|---|---|---|---|
| same | 4 | 1 | 20 | 0 | 0 |
| minor | 18 | 1 | 6 | 0 | 0 |
| moderate | 24 | 0 | 1 | 0 | 0 |
| severe | 25 | 0 | 0 | 0 | 0 |
| repaired | 1 | 24 | 0 | 0 | 0 |

Cost and time: 125 answers, 2420 tokens in and 477 out per answer (335 reasoning), 6.7 s per answer, $0.060 in all.

## Misses (scored pairs) and false alarms (same pairs)

| pair | expected | answer | Luna's differences |
|---|---|---|---|
| p019_2|same | same | worse | The staining appears to have spread: the leftward branch is longer and the irregular marked area near the lower end is more extensive. No clear repair or patch is visible. |
| p020_1|same | same | worse | The crack remains in the same position and spans a similar length, but the area at the curb lip appears more chipped and broken in Photo 2. The damage has worsened locally. |
| p026_2|same | same | repaired | The large localized dark patch visible in Photo 1 is gone in Photo 2; no new or enlarged damage is apparent. |
| p026_2|minor | worse | repaired | The broad dark patch visible in Photo 1 appears gone or substantially reduced in Photo 2. No new or enlarged damage is evident. |
| p027_1|same | same | worse | The opening and staining are still present. In the newer photo, damage appears to extend farther into the ceiling finish beside the opening, with more visible flaking and chips. |
| p029_2|minor | worse | same | No visible change in damage or condition between the photos. |
| p032_5|same | same | worse | Corrosion remains present and appears somewhat heavier and more widespread on sections of the foreground diagonal pipe and nearby horizontal piping. No piping appears replaced or refinished. |
| p041_2|repaired | repaired | worse | The crack appears to have widened substantially, especially through its middle and lower sections. No clear patch or repair is visible. |
| p042_1|minor | worse | same | The damage appears unchanged in location and extent. No clear new spalling, growth, or repair is visible. |
| p042_2|minor | worse | same | No clear change in the extent of the spalling or exposed reinforcement; differences appear limited to framing and lighting. |
| p044_1|minor | worse | same | The extent and location of the visible pooling appear essentially unchanged; no clear new or enlarged damage, or evidence of repair, is visible. |
| p044_1|moderate | worse | same | The water ponding and right-side deposits appear broadly similar in extent. No clear new or increased damage, or evidence of repair, is visible. |
| p044_3|minor | worse | same | No visible change in the extent or amount of efflorescence or staining. |
| p046_2|minor | worse | same | The visible cracks and staining appear in the same locations and to a similar extent. No clear new, enlarged, or repaired damage is evident. |
