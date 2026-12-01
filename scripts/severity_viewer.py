#!/usr/bin/env python3
"""Write index.html in a test-set folder: per item, report photo | same | minor | moderate | severe | repaired.

    uv run python scripts/severity_viewer.py [<severity_dir>]     default: data/test_set_severity
    uv run python scripts/severity_viewer.py --set dallas [<dir>] [--prompts <csv>]     default: data/test_set_dallas
        Dallas: one row per report photo in prompts.csv order, with its deficiency, then same..repaired with their
        wording; a photo not made yet shows an empty "not made yet" box; every category can be marked.

Offline: double-click index.html. Mark each photo too subtle / right / too strong (kept in the browser), then
"Copy marks as CSV" and paste the `checked` values into answer_key.csv (photo,checked per line).
"""
import csv
import json
import os
import sys
from pathlib import Path

from make_severity_edits import DEFECTS, ROOT

CATS = ["same", "minor", "moderate", "severe", "repaired"]


def rows(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def dallas(out_dir, prompts):
    """One group per report photo in prompts.csv order; a cell per category (photo None if not made yet)."""
    key = out_dir / "answer_key.csv"
    made = {(r["report_photo"], r["category"]): r["photo"] for r in rows(key)} if key.exists() else {}
    groups = {}
    for r in rows(prompts):
        g = groups.setdefault(r["id"], {"item_id": r["id"], "report": Path(os.path.relpath(ROOT / r["source"], out_dir)).as_posix(),
                                        "title": f"{r['id']} · {r['item']}", "notes": r["deficiency_short"], "cells": {}})
        photo = made.get((r["id"], r["category"]))
        g["cells"][r["category"]] = {"photo": photo if photo and (out_dir / photo).exists() else None, "defect": r["wording"]}
    return list(groups.values())


def meridian(out_dir):
    items = {r["item_id"]: r for r in rows(ROOT / "data/items.csv")}
    v2 = rows(ROOT / "data/test_set/answer_key.csv")
    rel = lambda p: Path(os.path.relpath(p, out_dir)).as_posix()
    groups = {}
    for r in rows(out_dir / "answer_key.csv"):
        g = groups.setdefault(r["item_id"], {"item_id": r["item_id"], "report": rel(ROOT / r["report_photo"]), "source": r["source"], "cells": {}})
        g["cells"][r["severity"]] = {"photo": r["photo"], "defect": DEFECTS[r["severity"]][r["item_id"].split("_", 2)[2]]}
    for r in v2:  # same, severe (worse) and repaired from v2: the rows made from the same source photo
        g = groups.get(r["item_id"])
        if g and r["source"] == g["source"] and r["edit"] in ("same", "worse", "repaired"):
            g["cells"][{"worse": "severe"}.get(r["edit"], r["edit"])] = {"photo": rel(ROOT / "data/test_set" / r["photo"])}
    for g in groups.values():
        i = items[g["item_id"]]
        g.update(title=f"{g['item_id']} · {i['description']} ({i['rating']})", notes=i["notes"])
    return sorted(groups.values(), key=lambda g: g["item_id"])


def main(out_dir, prompts=None):
    groups, mark, key, title = ((dallas(out_dir, prompts), CATS, "dallas_marks", "Dallas test set") if prompts
                                else (meridian(out_dir), ["minor", "moderate"], "severity_marks", "Severity set"))
    blob = json.dumps(groups, ensure_ascii=False).replace("</", "<\\/")
    html = (TEMPLATE.replace("__DATA__", blob).replace("__MARK__", json.dumps(mark)).replace("__KEY__", key)
            .replace("__TITLE__", title))
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    print(f"wrote {out_dir / 'index.html'}: {len(groups)} items")


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Re-Walk __TITLE__</title>
<style>
:root{--bg:#fafafa;--fg:#222;--card:#fff;--line:#ddd;--mute:#555;--btn:#fff;--on:#222;--onfg:#fff;--note:#a40}
@media (prefers-color-scheme:dark){:root{--bg:#161616;--fg:#e6e6e6;--card:#212121;--line:#444;--mute:#aaa;--btn:#2a2a2a;--on:#e6e6e6;--onfg:#161616;--note:#f90}}
body{font:14px system-ui,sans-serif;margin:16px;background:var(--bg);color:var(--fg)}
.item{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:10px;margin-bottom:14px}
.row{display:flex;gap:8px;overflow-x:auto}.cell{flex:0 0 260px}.cell img{width:260px;display:block;border:1px solid var(--line)}
.missing{width:260px;aspect-ratio:4/3;display:flex;align-items:center;justify-content:center;border:1px dashed var(--mute);color:var(--mute);box-sizing:border-box}
.cell b{display:block;margin:2px 0}.defect{font-size:12px;color:var(--mute);min-height:3em}
button{margin:2px 2px 0 0;padding:3px 6px;border:1px solid #888;background:var(--btn);color:var(--fg);border-radius:4px;cursor:pointer}
button.on{background:var(--on);color:var(--onfg)}.note{color:var(--note);font-size:12px}
</style></head><body>
<h2>__TITLE__: AI-edited test photos <button id="copy">Copy marks as CSV</button> <span id="n"></span></h2>
<p>Mark every photo (<span id="which"></span>): too subtle, right or too strong. Marks stay in this browser.</p>
<div id="app"></div>
<script>
const DATA = __DATA__, MARK = __MARK__, KEY = "__KEY__", ORDER = ["report","same","minor","moderate","severe","repaired"];
const MARKS = ["too_subtle","right","too_strong"];
document.getElementById("which").textContent = MARK.join(", ");
let marks = {}; try { marks = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(marks)); } catch (e) {} };
function render() {
  const app = document.getElementById("app"); app.innerHTML = "";
  for (const g of DATA) {
    const d = document.createElement("div"); d.className = "item";
    d.innerHTML = `<h3>${g.title}</h3>` + (g.notes ? `<div class="note">Report: ${g.notes}</div>` : "");
    const row = document.createElement("div"); row.className = "row"; d.appendChild(row);
    for (const k of ORDER) {
      const c = k === "report" ? {photo: g.report} : g.cells[k]; if (!c) continue;
      const cell = document.createElement("div"); cell.className = "cell";
      cell.innerHTML = `<b>${k === "report" ? "report photo" : k}</b>` + (c.photo ? `<img loading="lazy" src="${c.photo}">` : `<div class="missing">not made yet</div>`) + `<div class="defect">${c.defect || ""}</div>`;
      if (c.photo && MARK.includes(k)) for (const m of MARKS) {
        const b = document.createElement("button"); b.textContent = m.replace("_", " ");
        if (marks[c.photo] === m) b.className = "on";
        b.onclick = () => { marks[c.photo] = marks[c.photo] === m ? undefined : m; save(); render(); };
        cell.appendChild(b);
      }
      row.appendChild(cell);
    }
    app.appendChild(d);
  }
  const done = Object.values(marks).filter(Boolean).length, total = DATA.reduce((n, g) => n + MARK.filter(k => g.cells[k] && g.cells[k].photo).length, 0);
  document.getElementById("n").textContent = `${done} of ${total} marked`;
}
document.getElementById("copy").onclick = () => {
  const csv = "photo,checked\n" + Object.entries(marks).filter(([, v]) => v).map(([p, v]) => `${p},${v}`).join("\n");
  (navigator.clipboard ? navigator.clipboard.writeText(csv) : Promise.reject()).catch(() => prompt("Copy this:", csv));
};
render();
</script></body></html>
"""

if __name__ == "__main__":
    args = sys.argv[1:]
    prompts = Path(args.pop(args.index("--prompts") + 1)).resolve() if "--prompts" in args else None
    if prompts:
        args.remove("--prompts")
    is_dallas = prompts or ("--set" in args and args[args.index("--set") + 1] == "dallas")
    if "--set" in args:
        del args[args.index("--set"):args.index("--set") + 2]
    default = ROOT / ("data/test_set_dallas" if is_dallas else "data/test_set_severity")
    out = Path(args[0]).resolve() if args else default
    main(out, (prompts or out / "prompts.csv") if is_dallas else None)
