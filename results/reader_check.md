# Report reader check (11 PDFs in data/reports)

Made by hand on 2026-11-30 with `rewalk.pdf.read_report` (near_dup=True, the new default). Every kept photo was looked at on contact sheets,
and 10 random pages per report (pages that have an embedded photo) were rendered with the reader's boxes drawn on them.
Names, ids and counts only. There are 11 PDFs, not 12 (`data/reports/manifest.csv` lists 11).

Rules now: an image needs 150 px on each side and not be 1-bit; byte-identical images merge; images whose 32x24 grayscale correlation is at least 0.99
merge (first copy, lowest page, is kept and shown); a picture on 6 or more pages is a logo; an image that is at least 60% pure white (all channels 250 or more)
is a chart, table, label or plan and is dropped.

## Counts

"Old" is the old reader (exact merge only, logos on 3 or more pages). "Pictures" is the number of different byte-identical images of at least 150 px.

| report | pages | old photos (old logos dropped) | pictures | white images dropped | logos dropped (6+ pages) | near-duplicate merges | **kept** | non-photos kept | real photos kept | real photos wrongly merged | real photos missed |
|---|---|---|---|---|---|---|---|---|---|---|---|
| barrett_2021 | 43 | 148 (0) | 148 | 106 | 0 | 1 | 41 | 6 | 35 | 0 | 0 |
| gw_middle_2021 | 57 | 62 (1) | 63 | 8 | 1 | 0 | 54 | 3 | 51 | 0 | 0 |
| jh_johnson_2018 | 174 | 233 (0) | 233 | 2 | 0 | 5 | 226 | 3 | 223 | 0 | 34 |
| lyles_crouch_2021 | 47 | 67 (1) | 68 | 7 | 1 | 2 | 58 | 6 | 52 | 0 | 0 |
| meridian_2018 | 221 | 453 (0) | 453 | 3 | 0 | 225 | 225 | 6 | 219 | 0 | 3 |
| mpd4d_2014 | 136 | 122 (0) | 122 | 2 | 0 | 4 | 116 | 5 | 111 | 0 | 0 |
| mpd5d_2014 | 105 | 68 (0) | 68 | 2 | 0 | 2 | 64 | 4 | 60 | 0 | 0 |
| mpd5d_2021 | 271 | 0 (0) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| one_judiciary_2014 | 164 | 134 (5) | 139 | 2 | 0 | 13 | 124 | 5 | 119 | 0 | 0 |
| payne_2018 | 166 | 272 (0) | 272 | 1 | 0 | 133 | 138 | 3 | 135 | 0 | 0 |
| transportation_2021 | 36 | 108 (0) | 108 | 66 | 0 | 3 | 39 | 6 | 33 | 0 | 1 non-photo (signature) |

- Photos on 3 or more pages are normal: the largest merged photo is on 5 pages (one_judiciary_2014, the lobby photo), Meridian has 13 photos on 3 or 4 pages. All of them are kept.
- The old reader dropped 5 real photos of one_judiciary_2014 as "logos" (each shown on 3 or 4 pages as 300x300 copies). The new reader keeps them.
- Two logos are dropped in gw_middle_2021 and lyles_crouch_2021 (160x210 on 7 and 9 pages) in both the old and the new reader.

## Non-photos still kept (6 or fewer per report)

| report | ids by kind (ids as in the new run) |
|---|---|
| barrett_2021 | tables/charts: p005_1, p006_1, p010_1, p010_2; aerial map: p025_1; logo: p025_2 (Bureau Veritas) |
| gw_middle_2021 | table: p007_3; aerial map: p030_1; logo: p030_2 |
| jh_johnson_2018 | logos: p001_2 (DGS), p001_3 (DC Public Schools); chart: p010_1 |
| lyles_crouch_2021 | tables: p005_1, p006_2, p009_1, p009_2; aerial map: p028_1; logo: p028_2 |
| meridian_2018 | logos: p001_1 (DGS), p001_2 (DC Public Schools); charts: p010_1, p011_1, p016_1; drawing: p094_1 |
| mpd4d_2014 | page-1 banner (partly cut text): p001_1; charts: p008_1, p009_1, p009_2, p010_1 |
| mpd5d_2014 | banner: p001_1; charts: p008_1, p009_1, p010_1 |
| one_judiciary_2014 | banner: p001_1; charts: p008_1, p009_1, p009_2, p010_1 |
| payne_2018 | logos: p001_1, p001_2; chart: p010_1 |
| transportation_2021 | tables: p005_1, p006_1, p010_1, p010_2; aerial map: p025_1; logo: p025_2 |

Counted as photos on purpose: photos of monitors and name plates (Meridian p099_2, p106_2 to p106_4, p097_2), and the stacked double photos of jh_johnson_2018 (p020_*, p024_*, p055_*).

## Wrong merges and missed merges

- No real photo is wrongly merged in any report. The merge pairs with correlation below 0.995 were all looked at: jh_johnson_2018 (0.9917, a true duplicate: the same radiator cover), and a few number-label images in barrett_2021 and transportation_2021 and pie charts in mpd4d_2014 (non-photos that the white filter now removes before merging). Meridian has no pair below 0.995.
- Missed merges (the same picture kept twice): barrett_2021's cover photo is p001_1 (981x736) and p019_1 (545x372, a different crop). Correlation is below 0.99, so both stay. Harmless: both are real photos of one picture.
- The kept image of a merged Meridian photo is the report-body copy in all 216 merged photos (307x230, 306x230 or 172x230, never the stretched 300x300 appendix copy). 5 photos exist only as appendix 300x300 copies and are kept as such.

## Photos the reader misses (looked at 10 random pages per report)

- **Too narrow (real photos): 37.** Portrait photos 100 to 149 px wide and 230 px tall fail the 150 px rule: jh_johnson_2018 34 (129x230, for example pages 59, 62, 63, 65 to 68, 76, 78 to 81, 88, 89, 95, 104, 119, 121, 122, 124, 125, 127 to 129, 131, 132, 170, 171), meridian_2018 3 (pages 76, 84, 103). They show as red boxes on the rendered pages.
- Too small (not photos, correctly skipped): icons and bullets under 100 px (up to 651 per report).
- 1-bit images (payne_2018: 157, sizes of the photos) are the masks of photos that are kept; not a miss.
- Nothing else visible was missed on the 110 pages looked at: no vector-drawn or tiled photos were seen. The Bureau Veritas reports (barrett, gw_middle, lyles_crouch, transportation) keep every photo; small number-label images in their tables are dropped as white images (they are text).
- mpd5d_2021 is not scanned: it is a native PDF with text, but its photo frames are empty (no image is embedded), so 0 photos is correct.

## Proposed fix (not implemented)

Lower the side rule from 150 to 100 px but ask for an aspect ratio of at most 3 (longer side up to 3 times the shorter). On these 11 PDFs it adds 37 real photos (34 + 3) and 4 non-photos (a "4tell" logo twice, the DC stars logo, one signature); banners and tables (aspect 4 or more) stay out. It changes the stated rule "at least 150 px on each side", so it is left for a decision.
