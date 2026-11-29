# Re-Walk: Project Plan

**Team:** Jay Parmar and Ritvik Panchbhaiya. **Due:** first week of December 2026 (we're aiming for Fri Dec 4).

## Status (updated Nov 9)

We changed approach. We no longer try to find real repairs and real new damage across five buildings. We now use one real report, take new photos of that building, and use an AI image editor to make the changes we test. The old plan is saved in `PLAN_old_real_pairs.md`.

Already done and still useful: the Meridian report, its 51 photos, and its 26 outdoor items in `data/items.csv`. The other reports and `data/permits.csv` stay in the folder but aren't used.

## The idea

Engineers write long reports on the condition of buildings. Those reports cost about $10,000 and go out of date. Re-Walk checks whether an AI can compare a photo from an old report with a new photo of the same thing and say: **same, worse, repaired, or can't tell**.

To score an AI, we need to know the right answer. Real repairs are rare and hard to prove. So we make the changes ourselves. If we added the crack, we know the answer is "worse".

**What this can prove:** whether the models can spot a change of a known type and size, when the two photos were taken years apart.

**What it can't prove:** how well they'd do on real aging, because AI-drawn damage isn't real damage. The write-up has to say this plainly.

### Words you need

| Word | Meaning |
|---|---|
| PCA | Property Condition Assessment. An engineer's report on a building. |
| Item | One thing in a report, like "brick wall" or "steel door". |
| Old photo | The photo printed in the report. We never edit it. |
| Base photo | Our new photo of the item, before any AI edit. |
| Pair | The old photo plus a new photo, with a known right answer. |

---

## Part 1: The data (the main job)

### The report: Meridian Public Charter School

[Meridian report](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Meridian%20PCS%20-%20Final%20Report%202018.pdf), 2120 13th St NW, March 2018, by Hayat Brown.

- It has 26 rated outdoor items, and every one has a photo. Without the roofs, that's 23 items.
- Five of those have problems we can "repair": the brick wall and older chain-link fence (Poor), and the brick pavers, concrete paving and older retaining wall (Fair).
- It passes the 7-point test so far. The last check is seeing on Nov 14 that the building is still standing at that address. Page 3 uses the word "draft", which looks like template wording, and we've recorded it.
- No exterior permit has been filed since 2018, so the building has probably not been repaired.

**Backup:** [One Judiciary Square](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Attachment%20A1%20-MBB%20Condition%20Assessment%20Report%202014.pdf), 441 4th St NW (2014). It has 12 non-roof items with photos. We only use it if Meridian falls short.

### How each pair is made

The old photo is always the report's photo. The new photo starts as our base photo.

| Right answer | How we make the new photo | Which items |
|---|---|---|
| Same | AI changes something unrelated, like clouds or shadows. The item isn't touched. | All |
| Worse (obvious) | AI adds clear damage. | All |
| Worse (subtle) | AI adds smaller damage, still big enough that the old photo would have shown it. | All |
| Repaired | AI removes damage that shows in the old photo. | Only the five above |
| Can't tell | Take the "same" photo, then crop the item out, blur it, or cover it. | All |

Damage types by material:

- **Brick:** cracks, missing mortar, stains.
- **Steel:** rust, peeling paint.
- **Concrete and asphalt:** cracks, potholes.
- **Fences:** bent or rusted sections.
- **Windows and doors:** cracked glass, damaged frames.

Twelve items would give about 50 to 60 pairs.

### Rules that keep the test fair

1. **Every scored new photo goes through the editor, even "same".** Otherwise a model could get the answer just by noticing that a photo looks AI-made.
2. **Also run the base photos, unscored.** If a model says "same" on a base photo but "worse" on its no-change edit, it's reacting to the AI look, not the building.
3. **Check the base photo first.** Jay and Ritvik each compare the old photo with the base photo. If an item has really changed since 2018, it comes out of the edited set and we note it.
4. **Review every edit by hand.** Each of you checks separately: is the change there, is it only where we wanted, and is it believable? Retry a failed edit up to 3 times, and record how many failed.
5. **Check by computer too.** Measure how much of the picture changed outside the target area. If the editor alters the whole image, paste only the edited area back onto the real photo.
6. **No hints.** Test copies get random file names, no hidden photo data, the same size, and a mixed-up order. The answer key is kept separately.
7. **Count by item as well as by pair.** Sixty pairs from twelve items are still only twelve walls and doors.

**Easy test:** also compare each base photo directly with its edited version. A model that fails this can't see the change at all. A model that passes this but fails the main test is being thrown off by the angle, light or years between photos.

### Step by step

**Step 1: Get ready (Nov 9-13).** Get the professor's OK on the change. Pick the editor and try it on 3 phone photos of a wall, a sidewalk and a door near you. Make a Meridian photo sheet showing each old photo and its item.

**Step 2: Photograph Meridian (Sat Nov 14).** Open each old photo on your phone and stand where the engineer stood. Take three shots: **wide** (shows where it is), **matching** (same view as the old photo), and **close**. Keep location and time stamps on. Write down why if you can't get a shot.

- Stay on the public sidewalk. Don't climb, enter, or use a drone.
- Go on a weekend in daylight, so no students are in the shots.
- Go together. If asked to stop, stop and leave politely.

**Step 3: Reshoot if needed (Sun Nov 15).** Use the checkpoint below to decide whether to add One Judiciary Square.

**Step 4: Base check (Nov 15-17).** Blur faces and license plates before any photo goes to an AI service. Then do rule 3.

**Step 5: Make and review the edits (Nov 17-21).** Save the instruction given to the editor, the editor's version, and both reviewers' marks in `data/pairs.csv`.

**Handling edited photos:** these show fake damage on a real school. Keep "AI-edited" on every copy we share, and never post one without saying so. Report photos are marked for the client's sole use, so ask the professor before posting those. Our own base photos and edits are ours to share.

### Checkpoints

| When | We need | If not |
|---|---|---|
| Nov 13 | A believable change on at least 2 of the 3 practice photos | Try the second editor |
| Nov 15 | At least 10 Meridian items with a good matching shot | Add One Judiciary Square that day |
| Nov 22 | At least 40 approved pairs, including at least 5 repaired | Use Nov 28-29 for more shots. If repaired stays under 5, report the actual count and no percentage |

---

## Part 2: The right models

**Models we test:** keep the proposal's three, **Claude Sonnet 5.5**, **a GPT model on Azure**, and **open-weight Qwen** (Qwen3-VL is the safe default). Send 10 pairs through each before the full run. Confirm exact versions on official pages.

**Editor that makes the changes:** start with Google's Gemini image model (listed as Gemini 3.1 Flash Image, or "Nano Banana 2"), with FLUX.2 as the second choice. Neither company has a model in our test. GPT Image 2 can edit a marked area, but OpenAI's model is one we're testing, so we'll avoid it.

Third-party listings put Gemini at about 4 cents an image, so 180 tries would cost under $10. I couldn't reach Google's own price page, so check it before spending. Gemini adds a hidden watermark to its images, which is another reason for rule 1.

## Part 3: Everything else (one line each)

- **Read the report:** pull each item, rating and photo out of the PDF automatically.
- **Match photos to items:** find which report item a new photo belongs to, or say "none", compared against CLIP.
- **Compare old and new:** return a verdict with a one-line reason.
- **Repeat runs:** run each model three times on the same inputs to check consistency.
- **Swap test:** give the wrong photo on purpose to prove the model is really looking.
- **Change test:** measure how many AI-made changes it catches and how often it raises a false alarm, compared against always answering "same" and a simple CLIP similarity score.
- **Review page:** a simple page showing old photo, new photo, verdict and reason.
- **Cost and speed:** record usable verdicts, time and cost per item, against about $10,000 for a new report.

**Proposal wording that has to change:**

- **Data:** say it's one DC report, with AI-edited changes added to our new photos.
- **Deliverable:** call it a labeled set of before/after pairs with AI-made changes.
- **"Known changes" row:** replace "documented repairs" with the change test above. The report's text can't know about our edits, so "report text alone" no longer works as the comparison.

## Calendar

| Dates | What happens |
|---|---|
| Nov 9-13 | Professor's OK, pick the editor, practice photos, Meridian photo sheet |
| Nov 14-15 | Photograph Meridian, reshoots or backup |
| Nov 16-22 | Base check, make and review edits, 10-pair model test, build the reading and matching steps |
| Nov 23-29 | Run all models three times, extra shots if needed (Thanksgiving is Nov 26) |
| Nov 30-Dec 4 | Scoring, review page, write-up, submit |

## Files

- `data/reports/meridian_2018/`, `data/old_photos/meridian_2018/`: the report and its photos.
- `data/items.csv`: one row per report item.
- `data/sources.csv`: the 7-point test results.
- `data/new_photos/`: our base photos, untouched.
- `data/edited_photos/`: AI-edited versions. (New.)
- `data/pairs.csv`: one row per pair, with the right answer, edit instruction, editor version and both reviewers' marks. (New.)

## How we'll know the data part is done

1. Meridian has passed all 7 checks in `data/sources.csv`.
2. The report's file fingerprint still matches.
3. `data/pairs.csv` has at least 40 approved pairs, each marked by both reviewers.
4. Pick 10 pairs at random. Each one traces back to a report page, an old photo, a dated base photo, and the exact edit instruction.
5. The 10-pair test runs through all three models from start to finish and returns a verdict for each pair.

## Sources

- [Meridian report](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Meridian%20PCS%20-%20Final%20Report%202018.pdf)
- [One Judiciary Square report](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/publication/attachments/Attachment%20A1%20-MBB%20Condition%20Assessment%20Report%202014.pdf)
- [Gemini 3.1 Flash Image listing](https://tokencost.app/models/gemini-3-1-flash-image)
- [Gemini image editing and SynthID watermark, Google](https://developers.googleblog.com/en/introducing-gemini-2-5-flash-image/)
- [Editing model comparison, including GPT Image 2 and FLUX.2](https://aimlapi.com/blog/10-best-ai-photo-editing-models)
- Research that also builds test data by AI-editing images: [ViewDelta](https://arxiv.org/html/2412.07612), [The Change You Want To Detect](https://arxiv.org/html/2503.15683v1), [wildfire damage insertion](https://arxiv.org/html/2604.02479v1). None of these checks whether models pick up on AI editing traces, which is why we have rules 1 and 2.
