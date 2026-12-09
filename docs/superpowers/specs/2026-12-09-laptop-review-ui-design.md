# Re-Walk laptop UI: design

**Date:** 2026-12-09. **Mockup:** https://claude.ai/artifact/Xd1BmMtD8tsxZrxudQiBps (screens 1–3; the drawn photos are stand-ins).

## Intent

Engineers come back from a site re-walk with a folder of photos and the old PCA. They want the updated PDF out with as few clicks as possible, and they must be able to trust every photo that goes into it. Today's UI was built for the developers: a form, a table of identical "report.pdf" runs, a report page that opens on settings and zero-filled boxes, cards titled "p018_1 p018_1", and every photo decided one at a time before the PDF unlocks.

The redesign makes the app a **laptop review workspace** for that engineer.

## Goals

1. **Start a report in three obvious steps** (report PDF, photo folder, Start) and watch it run as plain-language steps, not a log.
2. **Find past reports by name and progress**, and resume a half-done review.
3. **Review fast:** a triage queue that puts "Needs you" first, one action to approve everything that looks fine, keyboard-first decisions, auto-advance.
4. **Spot small changes:** compare old and new side by side, with a wipe slider, or by holding to flip.
5. **Separate the two choices:** the condition now (same, worse, repaired, can't tell) and what goes in the PDF (new photo, keep old, not the same spot).
6. **Finish with a clear result:** download the updated PDF and the CSV, with what changed, worst first.

## Non-goals (this round)

- Phone layout beyond "doesn't break". Laptop (13–16", keyboard and mouse) is the target.
- Assigning a no-match photo to a report photo by hand. No-match photos stay listed, read-only. (Needs new API and `pdf_update` work; the user confirmed "not now" on 2026-12-09.)
- Asking the AI 5 times per photo for "5 of 5 agree" confidence. Triage uses today's flags (see Triage).
- Putting the Test 3b verdict prompt into the app. That's a separate open item in `plan.md`.
- Accounts or reviewer names. The app stays one user on localhost.

## Anti-goals (a failure even if it works)

- Any photo reaching the updated PDF without a human decision, including bulk approve. Bulk approve is one deliberate click that records an `accepted` review per photo.
- Losing the research options: the embedder choice stays, under "Advanced" (user's rule, see memory).
- A build toolchain or front-end framework.
- Breaking CLI runs: `report.html` must still be written and readable from disk.

## Constraints

- Plain HTML, CSS and JavaScript in `rewalk/static/`, no build step and no external resources (works offline). This is the existing house style.
- The FastAPI app keeps its safety rules: localhost only, Host and Origin checks, a run id is never turned into a path.
- The current review API stays the source of truth: `GET/POST /api/runs/<id>/review`, `GET/POST /api/runs/<id>/pdf`, `GET /api/runs/<id>/export.csv`, `results.json` served under `/runs/<id>/`.
- Old runs (no `flags`, `top`, `places`) must still open; features they can't support are hidden, as today.

## Approaches considered

- **A. Grow the generated `report.html`.** Smallest change, but one ~500-line Python-built file keeps doing two jobs (a printable report and a review workspace) with conflicting layouts.
- **B. A separate review page; `report.html` returns to being only the report.** *Chosen by the user.* A new static page reads `results.json` and the review API, so the backend barely changes, and each page can be designed for its job.
- **C. A front-end framework (React/Vite).** Rejected: adds a toolchain to a project that has none, for one screen.

## The design

### Pages and routes

| Page | Route | File |
|---|---|---|
| Home (start + your reports) | `/` | `rewalk/static/index.html` (rewritten) |
| Review workspace | `/runs/<id>/review` | `rewalk/static/review.html` (new), served by a new `GET` route declared **before** the `/runs` static mount |
| Static report | `/runs/<id>/report.html` | `rewalk/web_report.py`, review controls removed |

The review page reads its run id from the URL and fetches `/runs/<id>/results.json`, `/api/runs/<id>/review` and `/api/runs/<id>/pdf`.

### Home

- One-line promise, three numbered cards (report PDF, photos, Start). Start is disabled until both are chosen; the third card says what will happen ("We compare 25 new photos with 72 report photos").
- **Advanced settings** (collapsed): report date, matcher (MegaLoc recommended, DINOv2, CLIP), "Ask the AI about condition".
- **While running:** the five pipeline steps with done/active/waiting state and counts, a progress bar and time left, built from `status.json` progress lines. "You can close this tab." When done: "Start reviewing".
- **Your reports:** cards, newest first. Each shows the report name, report date and visit date, state, review progress ("16 of 25 decided"), and one main action: Continue review / Open / fix-it action for a failed run (e.g. "Add the report date and retry"). Research runs (CLI and test runs) collapse under "Show research runs (N)". A run counts as research when the app didn't start it (no `status.json`).
- **Report name:** the original upload file name, kept in `status.json` at upload. Today `info()` reports `results.json`'s `"report.pdf"` for done runs; it should prefer the saved name.

### Review workspace (laptop layout)

Three columns at ≥1200 px: queue (~300 px), photo (rest), context (~260 px). Under 1200 px the context column moves below the photo.

**Header:** back link, report name and dates, "N of M decided" bar, and **Build updated PDF**, disabled with "K left" until every replaced photo is decided.

**Queue (left):**
- Tabs: **Needs you · n**, **Looks fine · n**, **All · n**, plus **Not matched · n** and **No new photo · n** (read-only lists of `no_match`, `set_aside` and `no_new_photo`).
- Each row has a thumbnail of the new photo, the item name (caption, else "Photo p<page>"), the page, the AI's verdict and its state (✓ Use new / Kept old / Wrong spot, or "Check").
- **Approve the n that look fine** (Looks fine and All tabs): one click, one `accepted` review per undecided photo in that group.

**Photo (centre):**
- Item name, page, "photo i of M".
- AI line: verdict chip, the AI's one-line reason, and the flags in plain words ("The AI saw no change", "Weak match", "AI wasn't sure it's the same item").
- Compare modes: **Side by side**, **Slider** (new on the left, wipe with drag or the range input), **Flip** (hold to see the report photo). The mode is remembered for the session.
- **Condition now:** Same / Worse / Repaired / Can't tell, preselected from the AI.
- **In the updated PDF:** **Use the new photo** (primary), **Keep the old photo**, **Not the same spot** (opens the top-5 picker, see "Why this photo was matched").
- After a decision the next undecided photo in the current tab opens.

**Context (right):** where it goes (the page render with the photo outlined, from `places`), "What the report said" (caption plus page text), "Why this photo was matched" (top 5 with scores, Use this one / None of these), and a note box saved on blur.

**Keyboard** (shown as hints on the buttons, ignored while typing in the note):

| Key | Action |
|---|---|
| A | Use the new photo |
| K | Keep the old photo |
| W | Not the same spot |
| 1–4 | Condition: same, worse, repaired, can't tell |
| ↑ / ↓ | Previous / next photo in the queue |
| S | Next compare mode |
| Space (hold) | Flip to the report photo |

### Mapping to the review API (no schema change)

| UI | `POST /api/runs/<id>/review` |
|---|---|
| Use new photo, condition = AI's | `{status: "accepted"}` |
| Use new photo, condition changed | `{status: "changed", verdict}` |
| Keep the old photo | `{status: "wrong_match", match: "none"}` |
| Not the same spot → pick candidate | `{status: "wrong_match", match: "<id>"}` |
| Undo | `{status: "clear"}` |
| Note | resend the current decision with `note` |

The condition buttons are disabled when "Keep the old photo" or "Not the same spot" is chosen, because the API stores a condition only with an approved photo. Changing the condition after "Use new" re-posts as `changed` (or `accepted` if it's back to the AI's).

### Triage rule

- **Needs you:** the row has any `flags` (score under 1.5× the cutoff, `same_item` not "yes", AI said "same", verdict failed), or there is no verdict (verdicts were off).
- **Looks fine:** everything else.
- The rule lives in one JavaScript function in `review.html`, so a later k = 5 agreement signal can be added there. On Dallas (Test 5), holding "same" back gave 91% auto-approved at 1.1% risk. That test had no unchanged pairs, so the number is a best case and is not shown in the UI.

### Done state

When the PDF is made, the review page shows a result panel: download the updated PDF and the CSV, counts (worse, repaired, kept, no new photo), and the change list worst first, with reviewer notes. "Back to review" stays available; any new decision marks the PDF out of date ("Rebuild PDF").

### Static `report.html`

Keeps the summary, the cards (worst first), the set-aside, no-match and newer lists, and print styles. Its review controls, Pages view and PDF button move to the review page, and its JavaScript shrinks to the verdict filters. Served by the app, it shows a link "Open in review" (when `/api/runs/<id>/review` answers); from disk it has none.

### Look

Light neutral background, white cards, one blue for actions. Verdict chips: Worse orange, Repaired blue, Same grey, Can't tell purple. Each is a text label, never colour alone. Inter-style system sans for UI text (no web fonts, to stay offline). A dark theme follows the OS setting, as today. Touch targets ≥ 44 px, text contrast ≥ 4.5:1.

## Testing

- `tests/test_app.py`: the new `/runs/<id>/review` route (200 for a done run, 404 unknown, Host/Origin checks still apply), and that `info()` reports the saved upload name.
- `tests/test_review.py` stays green, since the API is unchanged.
- `web_report` tests updated for the removed review controls.
- The review page's triage and decision-mapping functions are small, pure JS functions. Checking them by hand in a browser against `runs/dallas_updated_demo` is enough; no JS test framework.

## Calls made while writing (check these)

- **Visit date** = the newest stored date among the run's replaced photos; the report date comes from `results.json`.
- **Run steps on the home page:** `status.json` progress lines are free text. The page maps known pipeline messages to the five steps and shows the latest raw line under the active step, so a message it doesn't know never hides progress.
- **"Not the same spot" without a pick** posts the same as "Keep the old photo" (`wrong_match`, `match: "none"`), so after a reload both show as "Kept old photo". The PDF result is the same either way, and no schema change is needed.
- **Research runs** = runs without `status.json` (CLI and test runs). They stay listed, behind "Show research runs".

## Left to the builder

- Exact spacing, sizes and copy within the rules above.
- How `index.html` polls run progress (today it polls every second; keep that).
- Thumbnail sizes (reuse `photos/` and `report_photos/` JPEGs; no new image processing).
