# Dallas City Hall test set (made 2026-12-01)

AI-edited copies of **35 photos** from the Dallas City Hall and Parking Garage PCA (Feb 2026, `data/reports/dallas_2026/report.pdf`). The set was first 25 photos (made 2026-12-01); 10 more were added the same day (prompts written, images not yet made). Each report photo already shows a named deficiency, so each gets five edits with a known answer:

- **same**: a faithful redraw
- **minor, moderate, severe**: the named deficiency made worse in steps
- **repaired**: the deficiency fixed as the report recommends

`prompts.csv` has the 175 prompts (35 photos x 5 categories) for review: 125 for the first 25 (made) and 50 for the 10 added (not made). `data/report_context_dallas.csv` has all 72 extracted photos with the PDF's deficiency and recommendation text, what each photo shows, and why it was or wasn't used. The photos are private; keep them local.

## The first 25 picks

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

## The 10 added (2026-12-01)

The user grew the set from 25 to 35: the 4 usable photos that were left out, the 5 carpet photos with a faint stain, and 1 more chosen by looking at the skipped photos. Each was looked at enlarged before its prompts were written. All have `blur_boxes` `[]` and no date stamp.

| id | page | system | item | deficiency | size | what is in frame / notes |
|---|---|---|---|---|---|---|
| p024_3 | 24 | Interior Floor Finishes | carpet | stains | 1024x1536 | grey speckled carpet fills the frame, dark smudgy streaks; chair legs at the edge |
| p025_3 | 25 | Interior Floor Finishes | carpet | stains | 1024x1536 | brown patterned carpet with blotchy stains; a bin and two fridges at the edges |
| p042_3 | 42 | Structure | concrete column | spalling, exposed stirrup | 1536x1024 | flash-lit column, a small patched spot where a rusty stirrup shows; small damage; 475x444 is 7% off square, so landscape (1024x1024 would also fit, one field) |
| p043_2 | 43 | Structure | concrete wall expansion joint | leaking joint: algae and rust staining | 1024x1536 | vertical joint with green algae and orange rust on both sides; large, clear |
| p024_2 | 24 | Interior Floor Finishes | carpet | stains (faint) | 1024x1536 | grey corridor carpet, soft dark patch left of centre; panel, bin and wall in frame |
| p025_1 | 25 | Interior Floor Finishes | carpet | stains (barely visible) | 1024x1536 | grey-brown aisle between blue panels; no clear stain, so "repaired" will look like "same"; the weakest of the 10 |
| p025_2 | 25 | Interior Floor Finishes | carpet | stains (faint) | 1024x1536 | dark grey corridor, a dark patch across the middle (part may be shadow); the best of the faint five |
| p026_1 | 26 | Interior Floor Finishes | carpet | stains (faint) | 1024x1536 | grey aisle with Christmas garlands, two bins and a wall calendar (tiny numbers); busy |
| p026_3 | 26 | Interior Floor Finishes | carpet | stains (faint) | 1024x1536 | light grey carpet fills the frame, faint streaks; **a person's boots at the left edge** (feet only, no face): no blur box, the AI keeps them |
| p032_3 | 32 | Mechanical/HVAC | chilled water pipe | corrosion | 1536x1024 | **the extra pick** (below): insulated pipe cut open to a rusted, pitted section under blue tape; rusty duct panel at the right |

By setting the set is now 7 exterior, 17 garage, 9 interior and 2 mechanical (35). 29 are portrait and 6 landscape. Carpet is 8 of the 35 (p026_2 and the 7 added), by the user's choice.

### The extra pick: p032_3 (runner-up p032_4)

Chosen from the skipped photos because the named deficiency is plainly visible (rusted, pitted pipe and a rusty duct panel), the pipe runs the full height of the frame and is lit and close, it is in an indoor mechanical room (a system the set has only twice, p029_2 and the rooftop pipes p032_5, against 17 garage photos), and the report's own repair (replace the corroded piping) is easy to draw and to see. The only text is a small DANGER label and a yellow tag, which is now allowed. Weak points: the exposed rusted section is only about 10% of the frame, and it is a third pipe-corrosion photo (p032_5, p048_1).

**Runner-up: p032_4** (same report paragraph): two large rusted vertical pipes and chipped paint on an air handler, but dark and busy (air handler, motor, ducts, boxes), and the rusty pipes take a smaller share of the frame. Also looked at and passed over: p031_1 and p031_2 (pump nameplates: the text is the picture), p031_3 (chiller, the deficiency is age, large logo), p023_2 (floor water damage not clear, busy), p043_1 (faint cracks, a big sign, cars), p021_1 (big ENTRANCE text, no damage visible), p020_2 and p023_1 (no damage visible).

### Prompt templates by group

| Group | Rows | Template |
|---|---|---|
| First 25 photos, original | 112 of 125 | the first wording, including the sentence "Do not add people, readable text or license plates." Minor for these 12 photos keeps its placed wording ("one more small X ..."). |
| First 25 photos, 13 minors remade | 13 | the generic size-based minor wording (plan.md lesson 20: "Add a small amount of new X that can be spotted fairly easily ... covering roughly 3-5% of the photo"), without the dropped sentence. p021_2, p042_2, p047_1, p027_1, p020_1, p032_5, p041_1, p044_1, p044_3, p045_1, p046_1, p046_2, p048_1. |
| 10 added photos | 50 | the latest templates for all five categories: generic minor, no placement; "Do not add people, readable text or license plates." is dropped (the user's decision); a date stamp would add "Remove the small date text in the corner." (none of the 10 has one). |

The first 125 rows of `prompts.csv` are not changed. The 50 added rows follow them in the same columns.

## How the choice was made

- **Usable: 29 of 72** (first pass; the user later added the 5 faint carpet photos and p032_3, so all 35 picks are now marked usable in `report_context_dallas.csv`). That is 7 exterior, 17 garage, 4 interior and 1 mechanical. A photo is usable if the item is large, clear and lit, there is one item, the deficiency is visible, and it is not the cover or the p. 8 overview.
- **Exterior and garage first:** 24 usable. 22 are picked. Left out at first as near-duplicates (both added later, see below): **p042_3** (a small exposed stirrup on a column, same page and deficiency as p042_2) and **p043_2** (a vertical wall joint with stains, like p044_2).
- **Filled with 3** from the usable interior and mechanical photos, one per system: carpet, ceiling, water heaters. The other usable interior photos, **p024_3** and **p025_3**, are carpet near-duplicates of p026_2 (added later, see below).
- Weak picks to watch in the review: p018_2 (the crack is faint, so minor and repaired may look alike), p044_1 (busy scene; distant cars and cones may be redrawn), p047_1 and p027_1 (dark, flash lit), p047_2 (small).
- No selected photo has a readable plate or a face, so every `blur_boxes` is `[]` (all 35). Cars in p044_1, p044_3 and p046_1 show no plate. p026_3 has a person's boots at the left edge: feet only, no face, nothing that identifies anyone, so no blur. No selected photo has a date stamp.

## Skipped (37 of 72 after the 10 were added)

The 43 "not usable" photos of the first pass, less the 6 later added (the 5 faint carpet photos and p032_3).

- **Not a deficiency photo (3):** p001_1 (cover), p008_1 (p. 8 overview), p037_1 (garage intro photo, no paragraph).
- **Readable text in frame (14):** nameplates, signs, logos or labels. p021_1, p024_1, p027_2, p028_1, p028_2, p031_1, p031_2, p031_3, p031_4, p035_3, p036_1, p043_1, p043_3, p049_2. (p032_3 was here and is now picked; text is allowed now.)
- **Deficiency not visible (15):** the report names age, performance or a part not shown, and the photo shows no damage. p020_2, p022_1, p023_1, p029_1, p030_1, p030_2, p030_3, p032_1, p032_2, p033_1, p033_2, p034_1, p034_2, p034_3, p035_1.
- **Carpet with a faint stain (0 left):** all 5 (p024_2, p025_1, p025_2, p026_1, p026_3) were added by the user's decision.
- **Busy, sideways or a person in frame (5):** p022_2, p023_2, p032_4, p035_2, p048_2.

## Paragraph matching

Each photo was matched to its row by the y-range of its picture against the paragraph blocks on the page. Every photo had exactly one overlapping paragraph, so no match is in doubt. Points to know:

- **p032_3 and p032_4** share one paragraph (chilled water piping); both pictures sit in its row.
- **p030_3**: the recommendation breaks over the page and continues at the top of p. 31. Both parts are joined in the CSV.
- **p022_1, p029_1, p033_1, p036_1**: the paragraph is taller than the picture; it is the only one in the row. A trailing system heading that the PDF puts in the same text block is left out.
- Quotes are exact except that line breaks are joined into single spaces (a hyphen at a line end is joined with no space). The PDF's own typo "age-elated" (p. 32) is kept.
- `item` has no leading "the", because the templates already say "the {item}".

## Status (2026-12-01)
The 50 prompts for the 10 added photos are written and dry-run checked; **no image is made yet** (the first 125 are). The dry run plans 175 images, 125 already made, 50 to make.

The first 25: all 125 images are made with `gpt-image-1.5` (about $15.29 with the 13 remakes; the price is a guess). The user eye-checked them: 112 right first time, 13 minor too subtle and remade once with a generic wording, then all right. MegaLoc matched all 125 to their own report photo. Details: plan.md "Dallas test set: done".
