# Re-Walk: Project Plan

**Team:** Jay Parmar and Ritvik Panchbhaiya. **Due:** first week of December 2026 (we're aiming for Fri Dec 4).

## Status (updated Nov 8)

Done: reports downloaded and fingerprinted, photos pulled out, `data/items.csv` built (130 outdoor rows, 79 in core buildings), `data/sources.csv` filled in, and DC permits saved to `data/permits.csv`. Next: desk scouting, then the Meridian visit on Nov 14.

## Why this plan exists

Engineers write long reports on the condition of buildings. Those reports cost about $10,000 and go out of date. Re-Walk checks whether an AI can compare a photo from an old report with a new photo of the same thing and say: **same, worse, repaired, or can't tell**.

The whole project depends on one thing: **real old reports with photos, and new photos of the same items.** So this plan spends most of its time on data. Everything else gets one line.

### Words you need

| Word | Meaning |
|---|---|
| PCA / FCA | Property (or Facility) Condition Assessment. An engineer's report on a building. Same idea for us. |
| Item | One thing in a report, like "brick wall, north side" or "steel door". |
| Pair | The old report photo and our new photo of the same item. |
| Permit | City record saying someone got approval to do construction work. |

---

## Part 1: The data (the main job)

### What the search found

- **Arlington:** the one public report I found ([Arlington Public Schools, 2023](https://www.apsva.us/departments/facilities-operations/long-range-plan-to-renovate-existing-school-facilities/)) is real and has ratings, but almost no photos of components. It can't give us old photos.
- **Alexandria, next door:** [20 separate building reports](https://www.acps.k12.va.us/departments/facilities-operations/office-of-educational-facilities/2021-facility-condition-assessments) from December 2021, by Bureau Veritas.
- **DC:** many reports on city websites, from 2014 to 2021. These are the strongest, because each rated item sits next to its photo.
- **Proof of repairs:** DC's [public permit database](https://maps2.dcgis.dc.gov/dcgis/rest/services/FEEDS/DCRA/MapServer) works and covers 2009 to 2026.

### The buildings we'll use

The number of old photos and rated items came from scanning each PDF by computer.

| # | Building | Report | Rated outdoor items | Why we want it |
|---|---|---|---|---|
| 1 | **[Meridian Public Charter School](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Meridian%20PCS%20-%20Final%20Report%202018.pdf)**, 2120 13th St NW | Mar 2018, Hayat Brown | 26 | Our first test building. Old brick wall rated Poor: "cracked bricks, open masonry walls and rusted window lintels", with an $802,050 repair listed. No exterior permit since. |
| 2 | **MPD 5th District police station**, 1805 Bladensburg Rd NE | [Oct 2014, 4tell](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Attachment%20A3%20-%20Comprehensive%20Facility%20Condition%20Assessment_0.pdf) and [Sep 2021, Spectrum](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Attachment%20J.4%20-%20Facility%20Condition%20Assessment%20.pdf) | 11 (8 with photos) | The only building with two reports. 2014 rated the painted steel Fair-Good. 2021 says "Exterior Curtain Wall - Corroded". A 2024 permit covers new entrance pavers and repainting. |
| 3 | **[One Judiciary Square](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Attachment%20A1%20-MBB%20Condition%20Assessment%20Report%202014.pdf)**, 441 4th St NW | Oct 2014, 4tell | 16 | Twelve years of possible change, downtown. Now called the Marion S. Barry Building. Permits from 2024 and 2025 cover terrace and window-wall replacement, our best "repaired" lead so far. |
| 4 | **[George Washington Middle](https://www.acps.k12.va.us/fs/resource-manager/view/63353a9b-fb5f-4167-aa3f-432010611c5b)**, 1005 Mount Vernon Ave, Alexandria | Dec 2021, Bureau Veritas | 10 labeled photos | Clear street views with captions. Moved up from backup after Charles Barrett failed the 7-point test. |
| 5 | **[Lyles-Crouch Academy](https://www.acps.k12.va.us/fs/resource-manager/view/959ab301-7a45-402d-b98b-13a456e89334)**, 530 S St Asaph St, Alexandria | Dec 2021, Bureau Veritas | 16 labeled photos | Larger old photos (615×409). Parking lot rated Poor, with potholes clearly visible. Good source of "same" examples too. |

**Backups, in order:** [Payne Elementary](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Payne%20Elementary%20School%20-%20Final%20Report.pdf) (2018, 23 rated items, 66 photos). [JH Johnson Middle](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/John%20Hayden%20Johnson%20Middle%20School-Final%20Report%201.pdf), 1400 Bruce Pl SE (2018). [4th District police](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Attachment%20A3%20-%20Comprehensive%20Facility%20Condition%20Assessment.pdf), 6001 Georgia Ave NW (2014). [ACPS Transportation Facility](https://www.acps.k12.va.us/fs/resource-manager/view/0769e7ff-1678-48f6-a876-aa4242e6e4d8), 3540 Wheeler Ave, Alexandria (2021).

### Reports we looked at and are not using

| Report | Why not |
|---|---|
| Arlington Public Schools 2023 | Only 4 photo-sized images in the whole PDF. No per-school reports. |
| [Charles Barrett Elementary](https://www.acps.k12.va.us/fs/resource-manager/view/6ea1575b-a21d-48a6-bf95-13c297d2d524) | Failed the test. Its "Exterior Walls in Failed condition" finding has the same ID numbers as the Transportation Facility report and is labeled for that building. |
| Engine 12 firehouse (2009) | Good photos, but the city [chose a developer to replace it](https://www.bisnow.com/news/washington-dc/construction-development/dc-fire-station-redevelopment-is-heating-up-119754). It may not stay standing. |
| Anacostia High (2018) | Sharpest DC photos, but the text says it's for "Yes Prep Public Schools", a different client. Held until explained. |
| Building 9, 1900 Massachusetts Ave SE | Many Poor ratings, but I couldn't confirm the building still stands. |
| Ward 3, 5, 6 reports | Whole pages are scanned pictures, so the text is hard to pull out. |
| Montgomery County, MD | Real, and about 226 buildings listed. Site visits were around 2025, so too recent to show change. |
| DC Housing Authority | Found the job posting, not the finished report. |

### Is each report real? The 7-point test

A report only counts if it passes all seven. Results go in `data/sources.csv`.

1. It's on an official government or school district website.
2. The cover names the building, address, date and engineering firm.
3. The firm is real and was hired for this work (contract number or portfolio page).
4. It follows the industry standard. (ASTM E2018 confirmed in every DC report and in George Washington Middle. Lyles-Crouch doesn't name a standard, though it's from the same Bureau Veritas project.)
5. It has real photos sitting next to rated items.
6. The address matches a real building that's still standing.
7. Nothing odd: wrong client, wrong address, or draft status we can't explain.

### Warnings already found

- **The 2021 police report has no photos in it.** It has about 259 captions, but the photo pages are nearly blank. We use it as written evidence only. Our old photos for that building come from 2014.
- **Barrett's report contains another building's finding**, copied in from the Transportation Facility. Other Alexandria findings need the same check: does the location name this building?
- **Alexandria photos are overview shots.** They have captions but aren't tied to individual ratings, so we match ratings by hand.
- **Meridian and JH Johnson call themselves "draft" on page 3**, though the files are named "Final". Both use the identical sentence, so it looks like template wording. We'll record it.
- **Payne has two addresses:** the cover says 305 15th St SE, while permits are under 1445 C St SE.
- **Old photos are small**, about 300 pixels wide in the DC reports. Hairline cracks won't show. We only judge changes visible in both photos.
- **A permit is a clue, not proof.** The 5th District permit (B2410430) is marked EXPIRED, so we must confirm the work with our own eyes. Small repairs often have no permit at all.
- **Watch the address quadrant.** 2120 13th St **SE** is a different place, and it showed up in my first search.
- **Reports are marked for the client's sole use**, and some carry a copyright notice. Ask the professor before posting old photos publicly. We can share links and labels instead.

### What nobody has checked yet

Photos are now pulled out and viewed for the 5th District, One Judiciary, Lyles-Crouch, George Washington Middle and Meridian's key pages. They match their labels. Still unknown:

- Whether the backup buildings' photos match their labels.
- Which items can be seen from the sidewalk. Many old photos were taken from terraces or roofs, and those won't count.
- What these buildings look like today.

Core buildings give 64 non-roof rows with photos. If only half can be re-shot from the sidewalk, that's about 30 pairs, below our 40 minimum. Payne is the first building to add.

### Step by step

**Step 1: Collect (Nov 9-10).** Download the reports into `data/reports/`. Record the link, date and a file fingerprint (SHA-256) so we can prove nothing changed.

**Step 2: Look at every photo (Nov 10-12).** Install a PDF tool (poppler), pull out the photos, and open them. Fill in one row per outdoor item in `data/items.csv`: building, page, item, rating, repair listed, photo file.

**Step 3: Desk scout (Nov 11-13).** Use Google Street View to check each item from a computer. Mark it: "can see from sidewalk", "maybe", or "no". Skip roofs and anything behind a fence. Street View is for scouting only, because I couldn't confirm its terms allow it in a dataset. [Mapillary](https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data) images are openly licensed (credit required), so we can use those if they're recent and match an item.

**Step 4: Check for repairs (Nov 12-13).** Pull DC permits filed after each report date for all shortlisted buildings. Then run the same search on every other DC report we can find, looking for roof, window, brick or paint work, because repaired examples will be rare.

**Step 5: Visit and photograph.**

| Date | Where |
|---|---|
| Sat Nov 14 | Meridian (the test run), then decide using the checkpoint below |
| Sun Nov 15 | One Judiciary Square |
| Sat Nov 21 | MPD 5th District |
| Sun Nov 22 | George Washington Middle and Lyles-Crouch |
| Nov 28-29 | Reshoots and backup buildings |

Rules for every visit:

- Stay on the public sidewalk. Don't climb, enter, or use a drone (the DC area is a no-drone zone).
- Go on weekends in daylight, so no students are in the shots.
- At the police station, carry a short letter from the professor. Don't photograph cameras, gates or security equipment. If asked to stop, stop and leave politely.
- Blur any faces and license plates before sharing.
- Go together.

For each item, open the old photo on your phone and stand where the engineer stood. Take three shots: **wide** (shows where it is), **matching** (same view as the old photo), and **close** (any damage). Keep location and time stamps on. Name files like `meridian_B2011-01_wide.jpg`. If you can't get a shot, write down why. Those become honest "can't tell" cases.

**Step 6: Decide the right answer for each pair (Nov 16-29).** Jay and Ritvik each label every pair alone, before any AI sees it. Then compare and settle differences together. Keep both original answers.

| Label | What we need |
|---|---|
| Repaired | We can see new work, and a permit or project record supports it |
| Worse | Clear new damage visible in the new photo |
| Same | Looks the same, no record of repairs |
| Can't tell | Blocked, too far, too blurry, or we can't be sure it's the same item |

Expect mostly "same". "Repaired" may be under 10 pairs. If so, we report the actual counts and don't claim a precise percentage.

### Checkpoints

| When | We need | If not |
|---|---|---|
| Nov 14, after Meridian | At least 8 of its 26 items photographed with a good match | Swap in backups with better sidewalk views |
| Nov 22 | At least 40 usable pairs (goal: 50 to 60) | Use Nov 28-29 for backups and shrink the model comparison |
| Nov 22 | At least 5 pairs labeled worse or repaired | Run the wider permit search, then add those buildings |

---

## Part 2: The right model (short version)

Keep the proposal's three: **Claude Sonnet 5.5**, **a GPT model on Azure**, and **open-weight Qwen**. Before building anything, send 10 real pairs to each to confirm it can take two images and give a clear verdict. Pick exact versions from current official pages: Azure lists newer GPT models, but I couldn't confirm which accept images, and sources conflict on the newest Qwen. Qwen3-VL is the safe default.

## Part 3: Everything else (one line each)

- **Read the reports:** pull each item, rating and photo out of the PDFs automatically.
- **Match photos to items:** find which report item a new photo belongs to, or say "none", compared against CLIP.
- **Compare old and new:** return a verdict with a one-line reason.
- **Repeat runs:** run each model three times on the same inputs to check consistency.
- **Swap test:** give the wrong photo on purpose to prove the model is really looking.
- **Text-only test:** check whether the report's words alone can find known changes.
- **Review page:** a simple page showing old photo, new photo, verdict and reason.
- **Cost and speed:** record usable verdicts, time and cost per item, against about $10,000 for a new report.
- **Proposal update:** change "DC buildings" to "DC and Alexandria, VA buildings".

## Calendar

| Dates | What happens |
|---|---|
| Nov 9-13 | Finish viewing photos, desk scouting, wider permit search |
| Nov 14-22 | Site visits, 10-pair model test using the Meridian pairs, build the reading and matching steps |
| Nov 23-29 | Finish labels, run all models, reshoots (Thanksgiving is Nov 26) |
| Nov 30-Dec 4 | Scoring, review page, write-up, submit |

## Files we'll create

- `data/sources.csv`: one row per report, with the 7-point test results.
- `data/items.csv`: one row per item, with old photo, new photos, both labels, final label and evidence.
- `data/reports/`, `data/old_photos/`, `data/new_photos/`: the actual files.
- `PLAN.md`: a copy of this plan in the project folder.

## How we'll know the data part is done

1. Every report used has passed all 7 checks in `data/sources.csv`.
2. File fingerprints still match the downloaded reports.
3. `data/items.csv` has at least 40 pairs, each with two independent labels and a final label.
4. Pick 10 rows at random. Each one traces back to a PDF page, an old photo, a new photo with a date and location, and its evidence.
5. The 10-pair test runs through all three models from start to finish and returns a verdict for each pair.

## Sources

- [DC report listings, DGS](https://dgs.dc.gov/publications?keys=facility+condition+assessment)
- [Alexandria 2021 assessments](https://www.acps.k12.va.us/departments/facilities-operations/office-of-educational-facilities/2021-facility-condition-assessments)
- [Arlington long-range plan](https://www.apsva.us/departments/facilities-operations/long-range-plan-to-renovate-existing-school-facilities/)
- [Montgomery County reports](https://ww2.montgomeryschoolsmd.org/departments/facilities/FCI/)
- [DC building permits](https://maps2.dcgis.dc.gov/dcgis/rest/services/FEEDS/DCRA/MapServer)
- [Engine 12 redevelopment](https://www.bisnow.com/news/washington-dc/construction-development/dc-fire-station-redevelopment-is-heating-up-119754)
- [Mapillary license](https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data)
- [Azure model list](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)
- [Qwen3-VL overview](https://docs.kanaries.net/articles/qwen3-vl)
