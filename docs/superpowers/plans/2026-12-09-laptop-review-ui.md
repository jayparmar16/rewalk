# Laptop review UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give engineers a laptop review workspace (`/runs/<id>/review`) and a clearer home page, and turn `report.html` back into a plain printable report.

**Architecture:** The pages are static and plain JS in `rewalk/static/` (`index.html`, `review.html`), sharing one logic file, `logic.js`, which holds the pure functions. They read `results.json` and the existing review/PDF API; the backend adds one route. `web_report.py` loses its review controls.

**Tech Stack:** FastAPI, plain HTML/CSS/JS (no build, no external resources), pytest, Node (only to run the logic check).

**Spec:** `docs/superpowers/specs/2026-12-09-laptop-review-ui-design.md`. Mockup: https://claude.ai/artifact/Xd1BmMtD8tsxZrxudQiBps

## Global Constraints

- No front-end framework, bundler, web font or CDN; everything works offline.
- Data from `results.json`, reviews and status goes into the page with `textContent` or attribute setters only. No `innerHTML` with data (house rule; test-checked).
- Review API unchanged: statuses `accepted | changed | wrong_match | clear`; `verdict` only with `changed`; `match` only with `wrong_match` (`"none"` or an id from the row's `top`).
- Host/Origin middleware and "never build a path from a run id" keep holding for the new route.
- Old runs without `flags`, `top`, `places` or `page_sizes` still open; the features they can't support are hidden.
- Research options stay: the embedder select (MegaLoc, DINOv2, CLIP) moves under "Advanced" and is not removed.
- Verdict chip labels: Same, Worse, Repaired, Can't tell; "No verdict" when verdicts were off. Colours: worse orange, repaired blue, same grey, can't tell purple, always with the text label.
- Touch targets ≥ 44 px, text contrast ≥ 4.5:1, dark theme via `prefers-color-scheme` as today.
- Keys: A use new, K keep old, W not the same spot, 1–4 condition (same, worse, repaired, can't tell), ↑/↓ previous/next photo, S next compare mode, hold Space to flip. Keys are ignored while focus is in an input, textarea or select.

## Review Focus

1. **A decision POST that fails** (409 after a re-run, network down) must not show as saved: the row keeps its old state and an error line appears. Owned by Task 4 (manual check step).
2. **Typing in the note box** must not trigger A/K/W or 1–4. Owned by Task 3 (`isTyping` in logic.js, tested).
3. **A run made with verdicts off** puts every photo in "Needs you", shows "No verdict", hides the condition buttons' AI preselection and hides "Approve the n that look fine". Owned by Task 3 (triage test) and Task 4.
4. **An old or CLI run** (no `top`, `places`, `flags`) opens the review page without errors; "Not the same spot" posts `match: "none"` with no picker, and the page outline is hidden. Owned by Task 5 (manual check on `runs/2026-11-30_*`).
5. **Captions or page text containing HTML** show as text. Owned by Task 3 (pytest: no `innerHTML` in `review.html`, `index.html`, `logic.js`).

---

### Task 1: Review route and page shell

**Files:**
- Modify: `rewalk/app.py` (add the route before `app.mount("/runs", ...)`)
- Create: `rewalk/static/review.html` (shell: header, three empty columns, `<script src="/static/logic.js">`)
- Modify: `rewalk/app.py` (mount `rewalk/static` at `/static` before the `/runs` mount)
- Test: `tests/test_app.py`

**Interfaces:**
- Produces: `GET /runs/{rid}/review` → `review.html` for a done run; `GET /static/logic.js`.

- [ ] **Step 1: Write the failing tests** in `tests/test_app.py`:

```python
def test_review_page_is_served_for_a_done_run(client):
    rid = upload(client, [("pdf", PDF), JPG]).json()["id"]
    wait(client, rid)
    page = client.get(f"/runs/{rid}/review")
    assert page.status_code == 200 and 'id="queue"' in page.text and "/static/logic.js" in page.text
    assert client.get("/static/logic.js").status_code == 200

def test_review_page_unknown_or_unsafe_run_is_404(client):
    assert client.get("/runs/nope/review").status_code == 404
    assert client.get("/runs/../review").status_code == 404

def test_review_page_refuses_a_foreign_host(client):
    assert client.get("/runs/x/review", headers={"host": "evil.test"}).status_code == 403
```

- [ ] **Step 2: Run them, expect FAIL** — `uv run pytest tests/test_app.py -k review_page -q` → 404 on the route.
- [ ] **Step 3: Implement** `review_page(rid: str) -> FileResponse` using `done_run(rid)` (so unknown is 404 and not done is 409), returning `static/review.html`; mount `StaticFiles(directory=Path(__file__).parent / "static")` at `/static`. Create `review.html` with `id="queue"`, `id="photo"`, `id="context"` sections and the script tag; create an empty `rewalk/static/logic.js`.
- [ ] **Step 4: Run, expect PASS** — the same command, then `uv run pytest -q` (all green).
- [ ] **Step 5: Commit** — `git add rewalk/app.py rewalk/static/review.html rewalk/static/logic.js tests/test_app.py && git commit -m "Add the review page route and shell"`

### Task 2: report.html goes back to being a report

**Files:**
- Modify: `rewalk/web_report.py` (remove `pages_view`, `panel`, `review_box`, the Pages/Overview tabs, the `.rev` blocks and the review/PDF JS; keep summary, filters, cards, lists, print CSS)
- Test: `tests/test_pipeline.py` (rewrite `test_report_has_review_controls_hidden_why_match_text_and_escapes_the_caption` and `test_report_css_styles_the_candidate_buttons_and_keeps_the_no_verdict_badge_readable`)

**Interfaces:**
- Produces: `report.html` with `<a id="open-review" hidden>Open in review</a>`. Its small script works out the run id from `location.pathname` (`/runs/<id>/report.html`), calls `GET /api/runs/<id>/review` and unhides the link (href `review`) when that answers 200. From disk the fetch fails and the link stays hidden.

- [ ] **Step 1: Write the failing test** (replaces the old review-controls test; keep its escaping, "Why this match", "Report text", flag filter and AI-use asserts):

```python
assert 'data-act=' not in html and 'id="tab-pages"' not in html and 'class="rev"' not in html
assert '<a id="open-review" hidden' in html and "innerHTML" not in html
```

- [ ] **Step 2: Run, expect FAIL** — `uv run pytest tests/test_pipeline.py -k report -q`.
- [ ] **Step 3: Implement** the removal. Drop the CSS rules that only styled removed parts; keep `.v.none{background:#4b5563;color:#fff}`.
- [ ] **Step 4: Run, expect PASS**, then `uv run pytest -q`.
- [ ] **Step 5: Commit** — `git commit -am "Make report.html a plain report; review moves to its own page"`

### Task 3: Shared logic (`logic.js`) and its check

**Files:**
- Modify: `rewalk/static/logic.js`
- Create: `tests/js/logic_check.js` (Node, `assert` module)
- Create: `tests/test_logic_js.py` (runs `node tests/js/logic_check.js`, skips when `shutil.which("node")` is None; also asserts that no static file contains `innerHTML`)

**Interfaces** (all on `window.RW`, and `module.exports = RW` when `module` exists so Node can load it):
- `triage(row) -> "needs" | "fine"`: `"needs"` when `row.flags?.length`, or `!row.verdict`, or `row.verdict.error`; else `"fine"`.
- `aiVerdict(row) -> "same" | "worse" | "repaired" | "cant_tell" | null`.
- `reviewBody(choice, condition, aiVerdict, match) -> object` for `POST /review`: `choice` is `"use" | "keep" | "wrong"`. `use` with `condition === aiVerdict` (or no condition) gives `{status:"accepted"}`; `use` with another condition gives `{status:"changed", verdict: condition}`; `keep` gives `{status:"wrong_match", match:"none"}`; `wrong` gives `{status:"wrong_match", match: match || "none"}`.
- `stateOf(review) -> "use" | "keep" | "wrong" | null`: accepted or changed → use; wrong_match with match none → keep; wrong_match with an id → wrong; none → null.
- `nextUndecided(order, reviews, currentId) -> id | null`: the first id after `currentId` in `order` with no review, wrapping; null if all are decided.
- `runSteps(progressLines, total) -> [{label, state: "done"|"active"|"waiting", detail}]`: 5 steps, "Read the report", "Check photo dates", "Match photos to the report", "Check condition with AI", "Ready for you". Lines are mapped by prefix: `"Reading the report"` → 0 active; `"Report dated"` → 0 done; `"Reading the new photos"` → 1 active; `/usable photos/` → 1 done; `"Matching with"` → 2 active; `"Verdict n/N"` → 3 active, detail `"Checked n of N"`; `"Done:"` → all done. The active step's detail falls back to the raw latest line.
- `isTyping(target) -> bool`: true for INPUT, TEXTAREA, SELECT or `isContentEditable`.
- `itemName(photo) -> string`: `photo.caption` if not blank, else `"Photo on page " + photo.pages[0]`.

- [ ] **Step 1: Write `tests/js/logic_check.js`** with `assert.strictEqual`/`deepStrictEqual` calls covering every bullet above, including: no verdict → needs; `{error}` → needs; flags `["AI says same"]` → needs; clean worse → fine; `reviewBody("use","worse","worse")` → accepted; `reviewBody("use","repaired","worse")` → changed/repaired; `reviewBody("wrong", null, "worse", undefined)` → match none; `nextUndecided(["a","b","c"], {b:{}}, "a") === "c"`; wrap-around; all decided → null; `runSteps(["Reading the report","Report dated 2026-02-20: 72 photos on 54 pages","Reading the new photos","25 usable photos, 0 set aside","Matching with megaloc + first","Verdict 3/25: p018_1"])` → states `done, done, done, active, waiting` and step 3 detail `"Checked 3 of 25"`; `isTyping({tagName:"TEXTAREA"}) === true`.
- [ ] **Step 2: Write `tests/test_logic_js.py`** and run `uv run pytest tests/test_logic_js.py -q` → FAIL (`RW` undefined).
- [ ] **Step 3: Implement** the functions in `logic.js`.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** — `git add rewalk/static/logic.js tests/js tests/test_logic_js.py && git commit -m "Add the shared review logic and its Node check"`

### Task 4: Review workspace: queue, decisions, keyboard, build PDF

**Files:**
- Modify: `rewalk/static/review.html`

**Interfaces:**
- Consumes: Task 1 route; Task 3 `RW.*`; `GET /runs/<id>/results.json`, `GET/POST /api/runs/<id>/review`, `GET/POST /api/runs/<id>/pdf`, `GET /api/runs/<id>/report_updated.pdf`, `GET /api/runs/<id>/export.csv`.

Build to the spec's "Review workspace" section and the mockup's screen 2:
- [ ] **Step 1: Header** with report name (`results.pdf`), report date, visit date (the newest `date` among `replaced`), "N of M decided" bar, and **Build updated PDF** (disabled with "K left" until all are decided).
- [ ] **Step 2: Queue** with tabs Needs you / Looks fine / All / Not matched / No new photo and counts. Rows show the new-photo thumbnail (`row.image`), `RW.itemName`, the page, the AI chip and the state. "Approve the n that look fine" posts `accepted` for each undecided fine row, one after another, and stops at the first error.
- [ ] **Step 3: Photo column** with the item heading, AI chip, reason, flags in plain words, condition buttons 1–4 (preselected from `RW.aiVerdict`; none preselected when verdicts are off; disabled after keep or wrong), and the three PDF buttons. After a successful POST the next item from `RW.nextUndecided` opens; on failure the state is left unchanged and the API's `detail` shows under the buttons.
- [ ] **Step 4: Keyboard** per Global Constraints, through one `keydown` listener that returns early on `RW.isTyping(e.target)`.
- [ ] **Step 5: Build PDF**: POST `/pdf`; on success show the done panel (download PDF, download CSV, counts of worse, repaired, kept and no new photo, and the change list worst first with notes). Any decision made after that relabels the button "Rebuild PDF".
- [ ] **Step 6: Manual check** on `runs/dallas_updated_demo` via `uv run python -m rewalk.app`. Decide 3 photos by keyboard; reload and see them kept. Bulk-approve; build the PDF. Stop the server mid-session and click A: an error shows and the row is not marked.
- [ ] **Step 7: Run** `uv run pytest -q` (the `innerHTML` check stays green). **Commit**: `git commit -am "Review workspace: triage queue, decisions, keys and PDF build"`

### Task 5: Review workspace: compare modes and context column

**Files:**
- Modify: `rewalk/static/review.html`

- [ ] **Step 1: Compare modes**: Side by side (old `report.photos[id].path`, new `row.image`); Slider (two stacked images, new on the left, `clip-path: inset(0 X% 0 0)` driven by a range input and by dragging); Flip (holding the button or Space shows the old photo). S cycles the modes; the mode lasts for the session (`sessionStorage`).
- [ ] **Step 2: Context column**: "Where it goes" (the page render `results.pages[page]`, with each `places[i].rect` outlined using `page_sizes` for the scale; hidden when either is missing); "What the report said" (caption plus `text`, first 600 characters); "Why this photo was matched" (the `top` list with scores, each with "Use this one" → `RW.reviewBody("wrong", null, null, id)`, plus "None of these" → keep; hidden when `top` is missing); and a note box saved on blur by re-posting the current decision with `note`.
- [ ] **Step 3: Under 1200 px** the context column moves below the photo (flex-wrap).
- [ ] **Step 4: Manual check**: the slider and flip on a Dallas photo; the outline sits on the right photo on page 18; an old run (`runs/2026-11-30_141650`) opens with no console errors and with the outline and top-5 hidden.
- [ ] **Step 5: Commit**: `git commit -am "Review workspace: compare modes and context column"`

### Task 6: Home page

**Files:**
- Modify: `rewalk/static/index.html` (rewrite)
- Modify: `README.md` (the "Web app" and "Review, re-pick and export" sections: describe the new home page and review page in 10–15 lines; remove the Pages-view text)

**Interfaces:**
- Consumes: `POST /api/runs`, `GET /api/runs` (rows already carry `pdf`, `state`, `counts`, `reviewed`, `progress[-1:]`, `error`), `GET /api/runs/<id>` (full `progress`), `RW.runSteps`.

- [ ] **Step 1: Start section**: the one-line promise; three numbered cards (PDF drop/browse, folder drop/browse plus "or some photo files", Start disabled until both are chosen, with a line saying what will happen); "Advanced settings" `<details>` with report date, matcher select (MegaLoc recommended, DINOv2, CLIP) and the verdicts checkbox. Same form fields as today's POST.
- [ ] **Step 2: Running state**: poll `GET /api/runs/<id>` every second; render `RW.runSteps` with a progress bar; on done show "Start reviewing" → `/runs/<id>/review`; on failure show the error and a retry hint (for the missing-date error: "Add the report date and retry", which opens Advanced and focuses the date).
- [ ] **Step 3: Your reports**: cards newest first. A run with a `status.json` is a report card (name `pdf`, state badge, "N of M decided" from `reviewed`/`counts.replaced`, main action Continue review / Open / Retry). Runs without one (the CLI) go behind "Show research runs (N)". Every done card also links "Printable report" → `report.html`. Telling them apart: add `"source": "app"` to the status dict in `start_run` and `"source": "cli"` in `info()`'s results.json fallback. Test in `tests/test_app.py`:

```python
def test_runs_say_where_they_came_from(client, tmp_path):
    rid = upload(client, [("pdf", PDF), JPG]).json()["id"]
    wait(client, rid)
    assert client.get("/api/runs").json()[0]["source"] == "app"
```

- [ ] **Step 4: Run** `uv run pytest -q` → PASS. **Manual check**: start a run on the Dallas sample with verdicts off; watch the steps; open review from the card; the research toggle lists the CLI runs.
- [ ] **Step 5: Commit**: `git commit -am "New home page: three steps, live run steps and report cards"`
