#!/usr/bin/env python3
"""Build data/test_set/index.html: a page for looking at each report photo next to its AI edits.

Run with the project venv, from the project root:
    .venv/bin/python -I scripts/build_viewer.py <project_root> [<test_set_dir>]

Open the page by double-clicking it; no server needed. Marks made on the page (ok / reject)
are kept in the browser, and "Download answer key" saves answer_key.csv with them filled in.
"""
import csv
import json
import os
import sys
from pathlib import Path

EDIT_ORDER = ["same", "same_mild", "same_hard", "same_copy", "same_light", "same_view", "worse", "worse_mild",
              "worse_hard", "repaired", "repaired_mild", "repaired_hard", "cant_tell"]


def main(root, test_set):
    key_path = test_set / "answer_key.csv"
    with open(key_path, newline="") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    items = {r["item_id"]: r for r in csv.DictReader(open(root / "data/items.csv", newline=""))}

    groups = {}
    for i, row in enumerate(rows):
        g = groups.setdefault(row["source"], {"source": row["source"], "decoy": row["report_photo"] == "none", "edits": []})
        g["edits"].append(i)
    for g in groups.values():
        g["src"] = os.path.relpath(root / g["source"], test_set)
        g["edits"].sort(key=lambda i: EDIT_ORDER.index(rows[i]["edit"]) if rows[i]["edit"] in EDIT_ORDER else 99)
        if g["decoy"]:
            school = g["source"].split("/")[2].rsplit("_", 1)[0].replace("_", " ").title()
            g.update(title="Decoy photo", subtitle=f"Another school ({school}). Right answer: no match.", meta=[])
        else:
            item = items.get(rows[g["edits"][0]]["item_id"], {})
            g.update(title=item.get("description", ""), subtitle=item.get("component", ""),
                     meta=[["Photo", Path(g["source"]).name], ["Rating", item.get("rating", "")],
                           ["Page", item.get("page", "")]],
                     notes=item.get("notes", ""))
            also = rows[g["edits"][0]].get("also_matches", "")
            if also:
                g["meta"].append(["Same picture as", ", ".join(Path(a).stem for a in also.split(";"))])
    ordered = sorted(groups.values(), key=lambda g: (g["decoy"], g["source"]))

    data = {"fields": fields, "rows": rows, "groups": ordered}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out = test_set / "index.html"
    out.write_text(TEMPLATE.replace("__DATA__", blob))
    print(f"wrote {out.relative_to(root)}: {len(rows)} edits of {len(ordered)} photos")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Re-Walk · AI-edited test set</title>
<style>
:root {
  --bg: #f5f4f0; --panel: #fff; --ink: #1d1c1a; --muted: #6d6a63; --line: #e2dfd7; --hover: #efede7;
  --same: #3a6ea5; --worse: #c2410c; --repaired: #1f7a43; --cant: #7254b8; --none: #5c5852;
  --ok: #1f7a43; --reject: #b42318; --focus: #2563eb; --shade: rgba(20, 19, 17, .92);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #131312; --panel: #1c1c1a; --ink: #ecebe6; --muted: #a29f97; --line: #2f2e2b; --hover: #262624;
    --same: #7fa9da; --worse: #f0905a; --repaired: #5cc487; --cant: #b39cf0; --none: #aaa59d;
    --ok: #5cc487; --reject: #f47a6f; --focus: #7aa2ff; --shade: rgba(0, 0, 0, .94);
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif; }
button, select { font: inherit; color: inherit; }
button:focus-visible, select:focus-visible, .tile:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }

header { position: sticky; top: 0; z-index: 5; background: color-mix(in srgb, var(--bg) 92%, transparent);
  backdrop-filter: blur(8px); border-bottom: 1px solid var(--line); }
.bar { max-width: 1500px; margin: 0 auto; padding: 14px 24px; display: flex; flex-wrap: wrap; gap: 10px 20px; align-items: center; }
h1 { font-size: 16px; margin: 0; letter-spacing: -.01em; }
.sub { color: var(--muted); font-size: 13px; }
.spacer { flex: 1; }
.chips { display: flex; gap: 6px; flex-wrap: wrap; }
.chip { border: 1px solid var(--line); background: var(--panel); border-radius: 999px; padding: 4px 11px; cursor: pointer;
  display: inline-flex; gap: 6px; align-items: center; font-size: 13px; }
.chip .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--c); }
.chip[aria-pressed="false"] { opacity: .45; }
.chip .n { color: var(--muted); font-variant-numeric: tabular-nums; }
select { border: 1px solid var(--line); background: var(--panel); border-radius: 8px; padding: 4px 8px; }
.progress { font-size: 13px; color: var(--muted); font-variant-numeric: tabular-nums; }
.btn { border: 1px solid var(--line); background: var(--panel); border-radius: 8px; padding: 6px 12px; cursor: pointer; }
.btn:hover { background: var(--hover); }
.btn.primary { background: var(--ink); color: var(--bg); border-color: var(--ink); }

main { max-width: 1500px; margin: 0 auto; padding: 20px 24px 80px; display: grid; gap: 18px; }
.group { background: var(--panel); border: 1px solid var(--line); border-radius: 14px; padding: 16px;
  display: grid; grid-template-columns: 260px 1fr; gap: 18px; }
.group[hidden] { display: none; }
.orig img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: 8px; display: block; background: var(--hover); }
.orig h2 { font-size: 15px; margin: 10px 0 2px; letter-spacing: -.01em; }
.orig .comp { color: var(--muted); font-size: 13px; margin: 0 0 8px; }
.orig dl { display: grid; grid-template-columns: auto 1fr; gap: 2px 10px; margin: 0; font-size: 12.5px; }
.orig dt { color: var(--muted); }
.orig dd { margin: 0; font-variant-numeric: tabular-nums; }
.orig .notes { font-size: 12.5px; color: var(--muted); margin: 8px 0 0; }
.tag { display: inline-block; font-size: 11px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }

.edits { display: grid; grid-template-columns: repeat(auto-fill, minmax(165px, 1fr)); gap: 12px; align-content: start; }
.tile { border: 1px solid var(--line); border-radius: 10px; overflow: hidden; background: var(--panel); cursor: zoom-in;
  display: flex; flex-direction: column; transition: border-color .15s; }
.tile[hidden] { display: none; }
.tile:hover { border-color: var(--muted); }
.tile.ok { border-color: var(--ok); box-shadow: inset 0 0 0 1px var(--ok); }
.tile.reject { border-color: var(--reject); box-shadow: inset 0 0 0 1px var(--reject); }
.thumb { position: relative; }
.thumb img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; display: block; background: var(--hover); }
.badge { position: absolute; top: 8px; left: 8px; background: var(--c); color: #fff; font-size: 11.5px; font-weight: 600;
  padding: 2px 8px; border-radius: 999px; letter-spacing: .01em; }
@media (prefers-color-scheme: dark) { .badge { color: #111; } }
.cap { padding: 8px 10px 10px; display: grid; gap: 6px; }
.cap .name { font-weight: 600; font-size: 13px; }
.cap .file { color: var(--muted); font-size: 12px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.marks { display: flex; gap: 6px; }
.mark { flex: 1; border: 1px solid var(--line); background: transparent; border-radius: 7px; padding: 3px 0; cursor: pointer; font-size: 12.5px; }
.mark:hover { background: var(--hover); }
.mark.ok[aria-pressed="true"] { background: var(--ok); border-color: var(--ok); color: var(--panel); }
.mark.reject[aria-pressed="true"] { background: var(--reject); border-color: var(--reject); color: var(--panel); }
.empty { text-align: center; color: var(--muted); padding: 60px 0; }

/* Compare view */
.lb { position: fixed; inset: 0; z-index: 10; background: var(--shade); color: #f1f0ec; display: grid;
  grid-template-rows: auto 1fr auto; }
.lb[hidden] { display: none; }
.lb-top { display: flex; gap: 14px; align-items: center; padding: 12px 20px; }
.lb-top .title { font-weight: 600; }
.lb-top .muted { color: #b5b2aa; font-size: 13px; }
.lb .btn { background: transparent; color: #f1f0ec; border-color: #4a4843; }
.lb .btn:hover { background: #2c2b28; }
.lb .btn[aria-pressed="true"] { background: #f1f0ec; color: #141412; border-color: #f1f0ec; }
.seg { display: inline-flex; }
.seg .btn { border-radius: 0; }
.seg .btn:first-child { border-radius: 8px 0 0 8px; }
.seg .btn:last-child { border-radius: 0 8px 8px 0; margin-left: -1px; }
.stage { min-height: 0; display: flex; align-items: center; justify-content: center; padding: 0 20px; gap: 16px; }
.stage figure { margin: 0; flex: 1; min-width: 0; height: 100%; display: flex; flex-direction: column; justify-content: center; }
.stage figure img { width: 100%; max-height: calc(100vh - 230px); object-fit: contain; display: block; }
.stage figcaption { font-size: 12.5px; color: #b5b2aa; margin-top: 6px; text-align: center; }
.slider { position: relative; height: calc(100vh - 230px); aspect-ratio: 4 / 3; max-width: 100%; cursor: ew-resize; user-select: none; touch-action: none; }
.slider img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: fill; pointer-events: none; }
.slider .top { clip-path: inset(0 calc(100% - var(--x, 50%)) 0 0); }
.slider .handle { position: absolute; top: 0; bottom: 0; left: var(--x, 50%); width: 2px; background: #fff; box-shadow: 0 0 0 1px rgba(0,0,0,.4); }
.slider .lab { position: absolute; top: 10px; font-size: 12px; background: rgba(0,0,0,.6); padding: 2px 8px; border-radius: 6px; }
.lb-bottom { padding: 12px 20px 16px; display: grid; grid-template-columns: 1fr auto; gap: 8px 24px; align-items: start; }
.prompt { font-size: 13px; color: #d6d3cb; max-width: 110ch; }
.prompt b { color: #f1f0ec; }
.keys { font-size: 12px; color: #8f8c85; grid-column: 1 / -1; }
kbd { font: 11px ui-monospace, Menlo, monospace; border: 1px solid #4a4843; border-radius: 4px; padding: 0 4px; }
.lb .marks { width: 220px; }
.lb .mark { border-color: #4a4843; color: #f1f0ec; padding: 6px 0; }
.lb .mark:hover { background: #2c2b28; }
.lb .mark.ok[aria-pressed="true"] { background: var(--ok); border-color: var(--ok); color: #111; }
.lb .mark.reject[aria-pressed="true"] { background: var(--reject); border-color: var(--reject); color: #111; }

@media (max-width: 800px) {
  .group { grid-template-columns: 1fr; }
  .stage { flex-direction: column; overflow: auto; }
}
</style>
</head>
<body>
<header>
  <div class="bar">
    <div>
      <h1>Re-Walk · AI-edited test set</h1>
      <div class="sub" id="summary"></div>
    </div>
    <div class="chips" id="chips" role="group" aria-label="Filter by answer"></div>
    <label class="sub">Set <select id="set"><option value="">All</option></select></label>
    <div class="spacer"></div>
    <span class="progress" id="progress"></span>
    <button class="btn primary" id="download" title="Saves answer_key.csv with your marks in the 'checked' column. Replace data/test_set/answer_key.csv with it.">Download answer key</button>
  </div>
</header>
<main id="groups"></main>

<div class="lb" id="lb" hidden role="dialog" aria-modal="true" aria-label="Compare photos">
  <div class="lb-top">
    <div>
      <div class="title" id="lb-title"></div>
      <div class="muted" id="lb-sub"></div>
    </div>
    <div class="spacer"></div>
    <div class="seg" role="group" aria-label="View">
      <button class="btn" data-mode="side">Side by side</button>
      <button class="btn" data-mode="slider">Slider</button>
    </div>
    <span class="muted" id="lb-pos"></span>
    <button class="btn" id="lb-prev" aria-label="Previous">←</button>
    <button class="btn" id="lb-next" aria-label="Next">→</button>
    <button class="btn" id="lb-close" aria-label="Close">Close</button>
  </div>
  <div class="stage" id="stage"></div>
  <div class="lb-bottom">
    <div class="prompt" id="lb-prompt"></div>
    <div class="marks">
      <button class="mark ok" data-mark="ok" aria-pressed="false">✓ OK</button>
      <button class="mark reject" data-mark="reject" aria-pressed="false">✕ Reject</button>
    </div>
    <div class="keys"><kbd>←</kbd> <kbd>→</kbd> next photo · <kbd>S</kbd> switch view · <kbd>O</kbd> ok · <kbd>R</kbd> reject · <kbd>Esc</kbd> close</div>
  </div>
</div>

<script>
const DATA = __DATA__;
const VERDICTS = [
  ["same", "Same", "--same"], ["worse", "Worse", "--worse"], ["repaired", "Repaired", "--repaired"],
  ["cant_tell", "Can't tell", "--cant"], ["", "No match", "--none"],
];
const VERDICT = Object.fromEntries(VERDICTS.map(([k, label, c]) => [k, { label, c }]));
const EDIT = { same: "Same", same_mild: "Same · mild", same_hard: "Same · hard", worse_mild: "Worse · mild",
  worse_hard: "Worse · hard", repaired_mild: "Repaired · mild", repaired_hard: "Repaired · hard", same_copy: "Plain copy", same_light: "New light", same_view: "New viewpoint",
  worse: "Worse", repaired: "Repaired", cant_tell: "Can't tell" };
const STORE = "rewalk-review";
const marks = JSON.parse(localStorage.getItem(STORE) || "{}");
const rows = DATA.rows;
const groupOf = {};
DATA.groups.forEach(g => g.edits.forEach(i => groupOf[i] = g));
const markOf = i => marks[rows[i].photo] ?? rows[i].checked ?? "";
const $ = s => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k === "class" ? e.className = v : k.startsWith("on") ? e[k] = v : e.setAttribute(k, v);
  e.append(...kids.filter(k => k != null));
  return e;
};

const active = new Set(VERDICTS.map(v => v[0]));
let setFilter = "";

// Header
const reportPhotos = DATA.groups.filter(g => !g.decoy).length;
$("#summary").textContent = `${rows.length} edited photos of ${reportPhotos} report photos and ${DATA.groups.length - reportPhotos} decoys`;
for (const [k, label, c] of VERDICTS) {
  const n = rows.filter(r => r.expected_verdict === k).length;
  if (!n) { active.delete(k); continue; }
  const chip = el("button", { class: "chip", "aria-pressed": "true", style: `--c: var(${c})` },
    el("span", { class: "dot" }), label, el("span", { class: "n" }, String(n)));
  chip.onclick = () => {
    active.has(k) ? active.delete(k) : active.add(k);
    chip.setAttribute("aria-pressed", active.has(k));
    applyFilters();
  };
  $("#chips").append(chip);
}
[...new Set(rows.map(r => r.set))].sort((a, b) => a - b).forEach(s => $("#set").append(el("option", { value: s }, `Set ${s}`)));
$("#set").onchange = e => { setFilter = e.target.value; applyFilters(); };

// Groups
const tiles = [];
for (const g of DATA.groups) {
  const orig = el("div", { class: "orig" },
    el("img", { src: g.src, alt: "Report photo", loading: "lazy" }),
    el("div", { class: "tag" }, g.decoy ? "Decoy" : "Report photo · 2018"),
    el("h2", {}, g.title),
    el("p", { class: "comp" }, g.subtitle),
    g.meta.length ? el("dl", {}, ...g.meta.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])) : null,
    g.notes ? el("p", { class: "notes" }, g.notes) : null);
  const edits = el("div", { class: "edits" });
  for (const i of g.edits) {
    const r = rows[i], v = VERDICT[r.expected_verdict];
    const tile = el("div", { class: "tile", tabindex: "0", role: "button", "aria-label": `${v.label}, ${EDIT[r.edit] || r.edit}` },
      el("div", { class: "thumb" }, el("img", { src: r.photo, alt: "", loading: "lazy" }),
        el("span", { class: "badge", style: `--c: var(${v.c})` }, v.label)),
      el("div", { class: "cap" },
        el("div", { class: "name" }, g.decoy ? "No-change edit" : EDIT[r.edit] || r.edit),
        el("div", { class: "file" }, r.photo),
        markButtons(i)));
    tile.dataset.i = i;
    tile.onclick = e => { if (!e.target.closest(".mark")) openLb(i); };
    tile.onkeydown = e => { if (e.key === "Enter") openLb(i); };
    tiles.push(tile);
    edits.append(tile);
  }
  const card = el("section", { class: "group" }, orig, edits);
  g.card = card;
  $("#groups").append(card);
}
$("#groups").append(el("div", { class: "empty", id: "empty", hidden: "" }, "No photos match these filters."));

function markButtons(i) {
  const wrap = el("div", { class: "marks" });
  for (const [m, label] of [["ok", "✓ OK"], ["reject", "✕ Reject"]]) {
    const b = el("button", { class: `mark ${m}`, "data-mark": m, "aria-pressed": "false" }, label);
    b.onclick = () => setMark(i, markOf(i) === m ? "" : m);
    wrap.append(b);
  }
  return wrap;
}

function setMark(i, m) {
  marks[rows[i].photo] = m;
  localStorage.setItem(STORE, JSON.stringify(marks));
  paintMarks();
}

function paintMarks() {
  for (const t of tiles) {
    const m = markOf(+t.dataset.i);
    t.classList.toggle("ok", m === "ok");
    t.classList.toggle("reject", m === "reject");
    t.querySelectorAll(".mark").forEach(b => b.setAttribute("aria-pressed", b.dataset.mark === m));
  }
  if (current != null) $("#lb").querySelectorAll(".mark").forEach(b => b.setAttribute("aria-pressed", b.dataset.mark === markOf(current)));
  const done = rows.filter((_, i) => markOf(i)).length;
  const rejected = rows.filter((_, i) => markOf(i) === "reject").length;
  $("#progress").textContent = `Reviewed ${done} of ${rows.length}` + (rejected ? ` · ${rejected} rejected` : "");
}

function applyFilters() {
  for (const t of tiles) {
    const r = rows[+t.dataset.i];
    t.hidden = !active.has(r.expected_verdict) || (setFilter && r.set !== setFilter);
  }
  let any = false;
  for (const g of DATA.groups) {
    const show = [...g.card.querySelectorAll(".tile")].some(t => !t.hidden);
    g.card.hidden = !show;
    any ||= show;
  }
  $("#empty").hidden = any;
}

// Compare view
let current = null, mode = "side";
const visible = () => tiles.filter(t => !t.hidden && !t.closest(".group").hidden).map(t => +t.dataset.i);

function openLb(i) {
  current = i;
  const r = rows[i], g = groupOf[i], v = VERDICT[r.expected_verdict];
  $("#lb-title").textContent = g.decoy ? "Decoy photo · answer: no match" : `${g.title} · expected: ${v.label}`;
  $("#lb-sub").textContent = `${g.decoy ? "No-change edit" : EDIT[r.edit] || r.edit} · ${r.photo}` + (g.decoy ? "" : ` · ${g.source.split("/").pop()}`);
  $("#lb-prompt").replaceChildren(el("b", {}, "Prompt: "), r.prompt);
  const vis = visible(), pos = vis.indexOf(i);
  $("#lb-pos").textContent = pos >= 0 ? `${pos + 1} / ${vis.length}` : "";
  document.querySelectorAll("[data-mode]").forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === mode));
  const stage = $("#stage");
  if (mode === "side") {
    stage.replaceChildren(
      el("figure", {}, el("img", { src: g.src, alt: "Original" }), el("figcaption", {}, g.decoy ? "Original (other school)" : "Report photo · 2018 · 307×230")),
      el("figure", {}, el("img", { src: r.photo, alt: "AI edit" }), el("figcaption", {}, `AI edit · set ${r.set}`)));
  } else {
    const box = el("div", { class: "slider" },
      el("img", { src: r.photo, alt: "AI edit" }),
      el("img", { src: g.src, alt: "Original", class: "top" }),
      el("div", { class: "handle" }),
      el("span", { class: "lab", style: "left: 10px" }, "Original"),
      el("span", { class: "lab", style: "right: 10px" }, "AI edit"));
    const move = e => {
      const b = box.getBoundingClientRect();
      box.style.setProperty("--x", `${Math.min(100, Math.max(0, (e.clientX - b.left) / b.width * 100))}%`);
    };
    box.onpointermove = move;
    box.onpointerdown = e => { box.setPointerCapture(e.pointerId); move(e); };
    stage.replaceChildren(box);
  }
  $("#lb").hidden = false;
  paintMarks();
}

function closeLb() {
  $("#lb").hidden = true;
  const t = tiles.find(t => +t.dataset.i === current);
  current = null;
  t?.focus();
}

function step(d) {
  const vis = visible(), pos = vis.indexOf(current);
  if (vis.length) openLb(vis[(pos + d + vis.length) % vis.length]);
}

$("#lb-close").onclick = closeLb;
$("#lb-prev").onclick = () => step(-1);
$("#lb-next").onclick = () => step(1);
document.querySelectorAll("[data-mode]").forEach(b => b.onclick = () => { mode = b.dataset.mode; openLb(current); });
$("#lb").querySelectorAll(".mark").forEach(b => b.onclick = () => setMark(current, markOf(current) === b.dataset.mark ? "" : b.dataset.mark));
document.addEventListener("keydown", e => {
  if ($("#lb").hidden) return;
  const k = e.key.toLowerCase();
  if (k === "escape") closeLb();
  else if (k === "arrowright") step(1);
  else if (k === "arrowleft") step(-1);
  else if (k === "s") { mode = mode === "side" ? "slider" : "side"; openLb(current); }
  else if (k === "o") setMark(current, markOf(current) === "ok" ? "" : "ok");
  else if (k === "r") setMark(current, markOf(current) === "reject" ? "" : "reject");
  else return;
  e.preventDefault();
});

// Download the answer key with marks in the "checked" column
$("#download").onclick = () => {
  const q = v => /[",\n]/.test(v) ? `"${String(v).replace(/"/g, '""')}"` : v;
  const lines = [DATA.fields.map(q).join(",")];
  rows.forEach((r, i) => lines.push(DATA.fields.map(f => q(f === "checked" ? markOf(i) : r[f] ?? "")).join(",")));
  const a = el("a", { href: URL.createObjectURL(new Blob([lines.join("\r\n") + "\r\n"], { type: "text/csv" })), download: "answer_key.csv" });
  a.click();
  URL.revokeObjectURL(a.href);
};

applyFilters();
paintMarks();
// Open straight to one photo with index.html#photo=set_1/abcd1234.jpg (add &mode=slider for the slider).
const hash = new URLSearchParams(location.hash.slice(1));
if (hash.get("mode")) mode = hash.get("mode");
const start = rows.findIndex(r => r.photo === hash.get("photo"));
if (start >= 0) openLb(start);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    main(root, Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else root / "data/test_set")
