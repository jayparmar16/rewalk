# Report context for the 26 test source photos

`data/report_context.csv` has one row per source photo used in `data/test_set/answer_key.csv` (the 26 Meridian 2018 photos; the 4 payne_2018 decoy sources are not included). It holds what the Meridian PDF says about each photo's item, a first-hand description of the photo, and a check of the edit wording.

## How it was built
1. Read the whole PDF text with PyMuPDF (221 pages), including every page that is not an item table: cover, contents, executive summary (pp. 3-20), item pages, the Appendix A photo gallery (pp. 150-209) and the Appendix B survey (pp. 210-221).
2. Parsed each item table (Item / Description / Condition / RUL / Plan Type / Quantity / Unit of Measure / Unit Cost / Comments) straight from the PDF text, not from items.csv. Also parsed the small "Type / Component Description / Plan Type / Year / Expenditures" repair tables after some item tables, and the forecast on p12.
3. Found every page each photo is printed on by comparing the source JPEG with every embedded image of 150 px or more (32x24 grayscale correlation as in `rewalk/pdf.py` `thumb`; true copies 0.9997 or more, next best image 0.82 or less). Captions are the text block just under the image on the Appendix A gallery pages. Item pages have no caption, so `caption` holds only gallery captions.
4. Looked at all 26 photos (2x enlarged copies, 3x crops where detail mattered), then judged the three edit-wording questions from the photo, the report, and the prompts in `data/test_set/answer_key.csv` and `scripts/make_severity_edits.py`.
5. No API calls, no Ollama, no changes to any other file.

## What the PDF contains
It is an iPlan table report. There are **no per-system narrative sections**. The only free text about condition is:
- The Comments field of item tables. Only one of the 26 items has comment text: B2011-01 (p28). Empty "Comments" labels: B2011-02 (p30), B2013-01 (p32), G2022-01 (p133).
- Repair lines: p12 (10-year forecast) and the small repair tables on pp. 24, 29, 134, 136, 139, 142, 144.
- Generic text: scope, definitions (pp. 16-17 define the Plan Types), summary tables (pp. 8, 10, 16, 18-20).
- Appendix B (pp. 211-221): yes/no survey answers (roof "less than 5 years in age: No", "cool roof: No", etc.).

So items.csv having notes for only B2011-01 is not a gap: the PDF has no other comments.

PDF pages used: 12-13 and 16-20 (summary, forecast); 28-42 and 133-147 (the 26 item tables); 29, 134, 136, 139, 142, 144 (repair lines); 150-209 (gallery captions, second copy of each photo); 211-215 (survey); 55, 59, 165, 168 (re-used photos).

## Counts
| Column | yes | no | doubtful |
|---|---|---|---|
| repair_edit_fair | 5 | 11 | 10 |
| worse_edit_fits | 25 | 1 | - |
| minor_moderate_fit | 24 | 2 | - |

Rows with comments: 1. Rows with a narrative entry: 4 (only B2011-01 is real condition prose; B2021-02 gets the Deferred Maintenance definition; B3011-02 and B3011-03 get the roof survey answer). Rows with recommended work: 6.

**repair_edit_fair**
- yes (5):
  - B2011-01: cracked brick and rusted lintels, visible and named by the report.
  - B3011-03: dirty, scuffed membrane.
  - G2031-02: cracked concrete; the report lists "Replace damaged concrete paving".
  - G2041-04: old, rusty, leaning fence; the report rates it Poor, replace in 2019.
  - G2042-01: weathered, stained concrete; the report lists a $1,500 repair.
- no (11): the item looks clean or fine, so nothing visible would change. B2011-02, B2011-03, B2022-01, B2032-01, B3011-02, G2022-01, G2031-01 (pavers level, none broken or stained), G2041-01, G2041-03, G2042-02, G2047-01.
- doubtful (10):
  - B2013-01: only white streaks on brick would change.
  - B2021-01 and B2021-02: the frames look fine at this size.
  - B2021-03: the wear is on the arch above the window, not what the prompt repairs.
  - B2031-01 and B2031-02: the varnish looks fine.
  - B3011-01: no broken slates visible.
  - G2033-01: the ramp and rail look fine.
  - G2041-02: the report lists "replace portions of ornamental fences", but none is visible.
  - G2047-02: the surface looks intact.

**worse_edit_fits**
- Problem item: B3011-02. The roof is a thin strip seen edge-on. Suggest "blisters and a long split in the light flat roof membrane between the vents and chimneys".
- Notes on yes rows:
  - B2013-01: "rust staining" is odd on aluminum; use dark water staining.
  - B2011-01 and G2031-02 already show damage.

**minor_moderate_fit**
- Problem items:
  - B3011-02 (MODERATE only): suggest "several blisters and a dark stain along the roof edge near the vents".
  - G2041-03 (both): the fence is a dark gate at a distance. Suggest MINOR "one bent section along the lower edge of the gate", MODERATE "a bent, sagging section of the gate with a gap at the bottom".
- Notes on yes rows:
  - B2013-01 MODERATE: the rust-brown stain should be a dark water streak.
  - B2031-01 MODERATE: the lower door frame is partly behind the railing; use the upper frame.
  - B2011-01 and G2031-02 already have damage.
  - B2022-01 shows mostly the annex's grid windows, with the curtain wall only at the right edge.
  - G2041-01: the screening is small, at top centre.

## items.csv discrepancies (26 Meridian rows checked)
Compared code, component, description, rating, rul_years, quantity, unit, notes, page, old_photo_count and the repair fields against the PDF.
- No field-level discrepancies; all 26 rows match.
- Missing from items.csv (not errors): plan_type, unit_cost, location (B2031-01 and B2031-02 are "Exterior"), gallery pages and captions, and the fact that three photos serve two items.
- B2011-01: quantity 35175 SF is the item table (p28, $37.86/SF); the repair line (pp. 12, 29) is 15,000 SF at $53.47/SF = $802,050. Both are in the PDF.
- B2021-02: the PDF Plan Type is "Deferred Maintenance" (p34), but no repair line or deficiency is listed anywhere.

## Photos printed under more than one item
- G2042-01_1 (Retaining Wall - Older) is also under C3024 "Metal Floor Grating" (p59, gallery p168). The grating is the largest object; the wall is the concrete curb around it.
- G2033-01_1 (Exterior Concrete Ramp) is also under C2014 "Railings" (p55, gallery p165).
- G2041-03_1 (Fence, Chain Link - New) is also under B2011-02 "Exterior Brick Wall- New Addition" (p30, gallery p156); same picture as B2011-02_2.jpeg.

## Narrative vs photos
- B2011-01: "cracked bricks, open masonry walls and rusted window lintels" (p28) is shown (open joints in the arch, rusted lintel with streaks).
- G2031-02 "Replace damaged concrete paving": shown (cracked, worn concrete).
- G2042-01 repair "Retaining wall and fence at side yard" ($1,500, 2018): partly shown (weathered, stained concrete, no clear cracks).
- G2041-02 "Replace portions of ornamental fences" ($1,000, 2018): not shown; the fence looks intact.
- G2041-04 (Poor, replace 2019): shown (old, rusty, leaning posts).
- G2031-01 and the other items: no defect named, none visible.
- B2021-03: no defect in the report, but orange rust or efflorescence stains on the brick arch above the window.
- B3011-02 and B3011-03: survey p215 says no cool (white or light) roof, but both roofs look white or light grey.
- G2042-01: survey p211 says basement windows have no grill or well cover, but the photo shows a steel grating over a window well.

## What to do with this
Most items are Good or Fair - Good, so the old photos show nothing for a repair to fix. A "repaired" edit is a fair test for only 5 of 26 items. For the rest, the edit has to be a visible refresh (repaint, replace) and the verdict is "same but newer", or the item should be left out of the "repaired" set. Report text beyond the item table exists for only B2011-01, so the verdict prompt can add rating, plan type, comments and recommended work, but not more narrative.
