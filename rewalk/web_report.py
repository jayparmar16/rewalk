"""Write report.html (plain HTML, relative image paths) from a results dict."""
from html import escape as e

CSS = """body{font:15px/1.4 system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 1em;color:#222}
.item{border:1px solid #ccc;border-radius:6px;padding:1em;margin:1.5em 0}
.row{display:flex;gap:1em;flex-wrap:wrap}.row figure{margin:0;flex:1 1 280px}
img{max-width:100%;border:1px solid #ddd}.thumbs img{height:90px;margin:2px}
.v{display:inline-block;padding:2px 10px;border-radius:12px;color:#fff;font-weight:600}
.same{background:#6b7280}.worse{background:#b91c1c}.repaired{background:#15803d}.cant_tell{background:#a16207}
.note{background:#fef3c7;padding:.5em 1em;border-radius:4px}"""


def thumbs(rows, label):
    def img(r):  # an unreadable photo has no image
        return f'<img src="{e(r["image"])}" title="{e(r["name"])}" style="height:90px">' if r["image"] else ""
    cells = "".join(f'<figure style="display:inline-block;margin:4px">{img(r)}<figcaption>{e(label(r))}</figcaption></figure>' for r in rows)
    return f'<div class="thumbs">{cells}</div>' if rows else "<p>None.</p>"


def write_report(results, path):
    photos = {p["id"]: p for p in results["report"]["photos"]}
    parts = [f"<!doctype html><meta charset=utf-8><title>Re-Walk report</title><style>{CSS}</style>",
             f"<h1>Re-Walk report</h1><p>Report: {e(results['pdf'])}, dated {e(results['report_date'])}. "
             f"Matching: {e(results['settings']['embedder'])} + {e(results['settings']['picker'])}.</p>",
             '<p class="note">Some of these images may be AI-edited. They can show made-up damage or repairs.</p>',
             f"<h2>Replaced photos ({len(results['replaced'])})</h2>"]
    for r in results["replaced"]:
        old = photos[r["report_photo"]]
        v = r["verdict"]
        if v is None:
            verdict = "<p>No verdict (skipped).</p>"
        elif "error" in v:
            verdict = f"<p>Verdict failed: {e(v['error'])}</p>"
        else:
            verdict = (f'<p><span class="v {e(v["verdict"])}">{e(v["verdict"].replace("_", " "))}</span> '
                       f'same item: {e(v["same_item"])}. {e(v["reason"])}</p>')
        page = results["pages"].get(str(old["pages"][0]))
        parts.append(f'<div class="item"><h3>{e(old["id"])} (report page {old["pages"][0]}) replaced by {e(r["name"])}</h3>{verdict}'
                     f'<p>New photo dated {e(r["date"])}, match score {r["score"]:.2f}.</p><div class="row">'
                     f'<figure><img src="{e(page)}"><figcaption>PDF page</figcaption></figure>'
                     f'<figure><img src="{e(old["path"])}"><figcaption>Old image</figcaption></figure>'
                     f'<figure><img src="{e(r["image"])}"><figcaption>New image</figcaption></figure></div></div>')
    parts += [f"<h2>Set aside ({len(results['set_aside'])})</h2>", thumbs(results["set_aside"], lambda r: f"{r['name']}: {r['reason']}"),
              f"<h2>No match ({len(results['no_match'])})</h2>", thumbs(results["no_match"], lambda r: f"{r['name']} ({r['score']:.2f})"),
              f"<h2>Newer photo found ({len(results['newer_found'])})</h2>",
              thumbs(results["newer_found"], lambda r: f"{r['name']} for {r['report_photo']}"),
              f"<h2>Report photos with no new photo ({len(results['no_new_photo'])})</h2>",
              thumbs([{**photos[i], "name": i, "image": photos[i]["path"]} for i in results["no_new_photo"]], lambda r: r["id"])]
    path.write_text("\n".join(parts), encoding="utf-8")
