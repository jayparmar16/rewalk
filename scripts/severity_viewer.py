#!/usr/bin/env python3
"""Write index.html in the severity set folder: per item, report photo | same | minor | moderate | severe | repaired.

    uv run python scripts/severity_viewer.py [<severity_dir>]     default: data/test_set_severity

Offline: double-click index.html. Mark each minor/moderate photo too subtle / right / too strong (kept in the
browser), then "Copy marks as CSV" and paste the `checked` values into answer_key.csv (photo,checked per line).
"""
import csv
import json
import os
import sys
from pathlib import Path

from make_severity_edits import DEFECTS, ROOT


def rows(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def main(out_dir):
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
        g.update(title=f"{i['description']} ({i['rating']})", notes=i["notes"])
    blob = json.dumps(sorted(groups.values(), key=lambda g: g["item_id"]), ensure_ascii=False).replace("</", "<\\/")
    (out_dir / "index.html").write_text(TEMPLATE.replace("__DATA__", blob), encoding="utf-8")
    print(f"wrote {out_dir / 'index.html'}: {len(groups)} items")


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Re-Walk severity set</title>
<style>
body{font:14px system-ui,sans-serif;margin:16px;background:#fafafa;color:#222}
.item{background:#fff;border:1px solid #ddd;border-radius:6px;padding:10px;margin-bottom:14px}
.row{display:flex;gap:8px;overflow-x:auto}.cell{flex:0 0 260px}.cell img{width:260px;display:block;border:1px solid #ccc}
.cell b{display:block;margin:2px 0}.defect{font-size:12px;color:#555;min-height:3em}
button{margin:2px 2px 0 0;padding:3px 6px;border:1px solid #888;background:#fff;border-radius:4px;cursor:pointer}
button.on{background:#222;color:#fff}.note{color:#a40;font-size:12px}
</style></head><body>
<h2>Severity set: AI-edited test photos <button id="copy">Copy marks as CSV</button> <span id="n"></span></h2>
<p>Mark every minor and moderate photo: too subtle, right or too strong. Marks stay in this browser.</p>
<div id="app"></div>
<script>
const DATA = __DATA__, ORDER = ["report","same","minor","moderate","severe","repaired"];
const MARKS = ["too_subtle","right","too_strong"];
let marks = {}; try { marks = JSON.parse(localStorage.getItem("severity_marks") || "{}"); } catch (e) {}
const save = () => { try { localStorage.setItem("severity_marks", JSON.stringify(marks)); } catch (e) {} };
function render() {
  const app = document.getElementById("app"); app.innerHTML = "";
  for (const g of DATA) {
    const d = document.createElement("div"); d.className = "item";
    d.innerHTML = `<h3>${g.item_id} &middot; ${g.title}</h3>` + (g.notes ? `<div class="note">Report: ${g.notes}</div>` : "");
    const row = document.createElement("div"); row.className = "row"; d.appendChild(row);
    for (const k of ORDER) {
      const c = k === "report" ? {photo: g.report} : g.cells[k]; if (!c) continue;
      const cell = document.createElement("div"); cell.className = "cell";
      cell.innerHTML = `<b>${k === "report" ? "report photo" : k}</b><img loading="lazy" src="${c.photo}"><div class="defect">${c.defect || ""}</div>`;
      if (k === "minor" || k === "moderate") for (const m of MARKS) {
        const b = document.createElement("button"); b.textContent = m.replace("_", " ");
        if (marks[c.photo] === m) b.className = "on";
        b.onclick = () => { marks[c.photo] = marks[c.photo] === m ? undefined : m; save(); render(); };
        cell.appendChild(b);
      }
      row.appendChild(cell);
    }
    app.appendChild(d);
  }
  const done = Object.values(marks).filter(Boolean).length, total = DATA.reduce((n, g) => n + ["minor","moderate"].filter(k => g.cells[k]).length, 0);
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
    main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "data/test_set_severity")
