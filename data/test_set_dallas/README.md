# Dallas City Hall test set (made 2026-12-01)

AI-edited copies of 25 photos from the Dallas City Hall and Parking Garage PCA (Feb 2026, `data/reports/dallas_2026/report.pdf`). Each report photo already shows a named deficiency, so each gets five edits with a known answer:

- **same**: a faithful redraw
- **minor, moderate, severe**: the named deficiency made worse in steps
- **repaired**: the deficiency fixed as the report recommends

`prompts.csv` has the 125 prompts (25 photos x 5 categories) for review. `data/report_context_dallas.csv` has all 72 extracted photos with the PDF's deficiency and recommendation text, what each photo shows, and why it was or wasn't used. The photos are private; keep them local.

## The 25 picks

| id | page | system | item | deficiency | why picked |
|---|---|---|---|---|---|
| p018_1 | 18 | Structure | concrete planter edge | spalling, exposed rebar | clearest exterior spalling |
| p018_2 | 18 | Structure | concrete wall at the roof edge | faint diagonal crack | the only exterior wall; weakest pick (thin crack) |
| p019_1 | 19 | Structure | roof expansion joint | cracked joint filler | large, clear, lit |
| p019_2 | 19 | Structure | concrete soffit | water staining | stain plainly visible |
| p020_1 | 20 | Structure | concrete planter wall | vertical crack | clear crack through wall and step |
| p021_2 | 21 | Roof | gravel-covered roof | bare dark patches | the only usable roof photo |
| p032_5 | 32 | Mechanical/HVAC | rooftop condenser water piping | corrosion | outdoors on the roof, rust clear |
| p041_1 | 41 | Structure | concrete ceiling beam | black drips at failed joint | plaza-deck leak, plainly visible |
| p041_2 | 41 | Structure | concrete garage floor slab | long crack | large, clear, lit |
| p042_1 | 42 | Structure | concrete garage floor slab | spalling | large, clear |
| p042_2 | 42 | Structure | concrete beam | spalling, exposed bars | damage large and clear |
| p044_1 | 44 | Structure | garage floor | standing water | the only standing-water photo (busy scene) |
| p044_2 | 44 | Structure | concrete wall expansion joint | deteriorated joint | clear, daylight |
| p044_3 | 44 | Structure | concrete garage wall | efflorescence | large streaks (a car in frame) |
| p045_1 | 45 | Structure | concrete corner wall | diagonal cracks, efflorescence | clear |
| p045_2 | 45 | Structure | concrete ramp | worn, cracked topping | large, clear |
| p046_1 | 46 | Structure | concrete column | rust-brown water staining | clear (a car behind) |
| p046_2 | 46 | Exterior Walls | concrete retaining wall | vertical cracks, staining | outdoors at the ramp, daylight |
| p047_1 | 47 | Interior Doors | steel stairwell door | corrosion | the rust at the latch edge is clear (dark, flash lit) |
| p047_2 | 47 | Exterior Stairs | stairwell steps | dirt and debris | outdoors; medium clarity (small photo) |
| p048_1 | 48 | Fire Protection/Suppression | overhead steel pipe | corrosion | large, clear |
| p049_1 | 49 | Electrical Distribution | pair of electrical cabinets | rust | rust obvious |
| p026_2 | 26 | Interior Floor Finishes | carpet | stains | clearest carpet stain of 8 |
| p027_1 | 27 | Interior Ceiling Finishes | ceiling | water damage | clearest interior damage (flash lit, dark) |
| p029_2 | 29 | Domestic Water Distribution | water heater installation | wooden pallet supports | mechanical fill; lit, large |

By setting: 7 exterior (p032_5 counted here: a rooftop, in the open), 15 garage (p046_2 and p047_2 are outdoors at the garage), 2 interior, 1 mechanical. 21 are portrait (1024x1536) and 4 landscape.

## How the choice was made

- **Usable: 29 of 72.** That is 7 exterior, 17 garage, 4 interior and 1 mechanical. A photo is usable if the item is large, clear and lit, there is one item, the deficiency is visible, and it is not the cover or the p. 8 overview.
- **Exterior and garage first:** 24 usable. 22 are picked. Left out as near-duplicates: **p042_3** (a small exposed stirrup on a column, same page and deficiency as p042_2) and **p043_2** (a vertical wall joint with stains, like p044_2).
- **Filled with 3** from the usable interior and mechanical photos, one per system: carpet, ceiling, water heaters. The other usable interior photos, **p024_3** and **p025_3**, are carpet near-duplicates of p026_2.
- Weak picks to watch in the review: p018_2 (the crack is faint, so minor and repaired may look alike), p044_1 (busy scene; distant cars and cones may be redrawn), p047_1 and p027_1 (dark, flash lit), p047_2 (small).
- No selected photo has a readable plate or a face, so every `blur_boxes` is `[]`. Cars in p044_1, p044_3 and p046_1 show no plate. No selected photo has a date stamp.

## Skipped (43 not usable)

- **Not a deficiency photo (3):** p001_1 (cover), p008_1 (p. 8 overview), p037_1 (garage intro photo, no paragraph).
- **Readable text in frame (15):** nameplates, signs, logos or labels. p021_1, p024_1, p027_2, p028_1, p028_2, p031_1, p031_2, p031_3, p031_4, p032_3, p035_3, p036_1, p043_1, p043_3, p049_2.
- **Deficiency not visible (15):** the report names age, performance or a part not shown, and the photo shows no damage. p020_2, p022_1, p023_1, p029_1, p030_1, p030_2, p030_3, p032_1, p032_2, p033_1, p033_2, p034_1, p034_2, p034_3, p035_1.
- **Carpet with a faint stain (5):** p024_2, p025_1, p025_2, p026_1, p026_3.
- **Busy, sideways or a person in frame (5):** p022_2, p023_2, p032_4, p035_2, p048_2.

## Paragraph matching

Each photo was matched to its row by the y-range of its picture against the paragraph blocks on the page. Every photo had exactly one overlapping paragraph, so no match is in doubt. Points to know:

- **p032_3 and p032_4** share one paragraph (chilled water piping); both pictures sit in its row.
- **p030_3**: the recommendation breaks over the page and continues at the top of p. 31. Both parts are joined in the CSV.
- **p022_1, p029_1, p033_1, p036_1**: the paragraph is taller than the picture; it is the only one in the row. A trailing system heading that the PDF puts in the same text block is left out.
- Quotes are exact except that line breaks are joined into single spaces (a hyphen at a line end is joined with no space). The PDF's own typo "age-elated" (p. 32) is kept.
- `item` has no leading "the", because the templates already say "the {item}".

## Status (2026-12-01)
All 125 images are made with `gpt-image-1.5` (about $15.29 with the 13 remakes; the price is a guess). The user eye-checked them: 112 right first time, 13 minor too subtle and remade once with a generic wording, then all right. MegaLoc matched all 125 to their own report photo. Details: plan.md "Dallas test set: done".
