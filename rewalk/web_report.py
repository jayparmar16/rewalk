"""Write report.html (one static file, relative image paths, no external resources) from a results dict."""
from html import escape as e

CSS = """
:root{--bg:#f6f7f9;--card:#fff;--fg:#1f2328;--muted:#5b636d;--line:#d6dae0;--note:#fef3c7;--notefg:#5c4300;--accent:#1d4ed8;--btn:#1d4ed8}
@media(prefers-color-scheme:dark){:root{--bg:#14171a;--card:#1d2125;--fg:#e6e8ea;--muted:#9aa3ad;--line:#343a41;--note:#3d3210;--notefg:#f3dc9a;--accent:#7aa7ff}}
*{box-sizing:border-box}[hidden]{display:none!important}
body{font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--fg);margin:0;padding:1.2rem 1rem 3rem}
main{max-width:1200px;margin:0 auto}
a{color:var(--accent)}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
h1{font-size:1.6rem;margin:.2rem 0 .6rem}h2{font-size:1.2rem;margin:2rem 0 .6rem}
.back{font-size:.9rem}
dl.meta{display:grid;grid-template-columns:max-content 1fr;gap:.2rem 1rem;margin:.5rem 0 1rem}
dl.meta dt{color:var(--muted)}dl.meta dd{margin:0;overflow-wrap:anywhere}
.note{background:var(--note);color:var(--notefg);padding:.6rem 1rem;border-radius:6px;margin:1rem 0}
.summary{display:flex;flex-wrap:wrap;gap:.6rem;margin:1rem 0;padding:0;list-style:none}
.summary li{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.5rem .9rem;min-width:7rem}
.summary b{display:block;font-size:1.5rem;line-height:1.1}.summary span{color:var(--muted);font-size:.85rem}
.filters{display:flex;flex-wrap:wrap;gap:.5rem;margin:1rem 0}
.filters button{font:inherit;padding:.35rem .9rem;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:999px;cursor:pointer}
.filters button[aria-pressed=true]{background:var(--btn);border-color:var(--btn);color:#fff;font-weight:600}
.item{background:var(--card);border:1px solid var(--line);border-left:6px solid var(--line);border-radius:8px;padding:1rem;margin:1rem 0;break-inside:avoid}
.item.worse{border-left-color:#b91c1c}.item.repaired{border-left-color:#15803d}.item.cant_tell{border-left-color:#b45309}.item.same{border-left-color:#6b7280}
.item h3{font-size:1rem;margin:0 0 .5rem;overflow-wrap:anywhere}
.v{display:inline-block;padding:.1rem .7rem;border-radius:999px;color:#fff;font-weight:700;font-size:.9rem;margin-right:.4rem}
.v.same{background:#4b5563}.v.worse{background:#b91c1c}.v.repaired{background:#15803d}.v.cant_tell{background:#b45309}.v.none{background:#4b5563}
.reason{font-size:1.1rem;margin:.4rem 0}
.facts{color:var(--muted);font-size:.9rem;margin:0 0 .8rem}
.imgs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem}
.imgs figure,.pages figure{margin:0}
.imgs img{width:100%;height:auto;max-height:70vh;object-fit:contain;background:#0001;border:1px solid var(--line);border-radius:4px;display:block}
figcaption{font-size:.85rem;color:var(--muted);margin-top:.2rem;overflow-wrap:anywhere}
.pages{display:flex;flex-wrap:wrap;gap:.8rem;margin-top:.8rem}
.pages img{height:110px;width:auto;border:1px solid var(--line);border-radius:4px;display:block}
details{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:1rem 0;padding:.2rem 1rem}
summary{cursor:pointer;font-weight:600;padding:.6rem 0}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:.8rem;padding:.5rem 0 1rem}
.grid figure{margin:0}.grid img{width:100%;height:100px;object-fit:cover;border:1px solid var(--line);border-radius:4px;display:block}
.none{color:var(--muted)}
@media(max-width:600px){.imgs{grid-template-columns:1fr}dl.meta{grid-template-columns:1fr}}
@media print{body{background:#fff;color:#000}.filters,.back{display:none}.item{border-color:#999}.imgs img{max-height:9cm}.v{border:1px solid #000}}
"""

# Without JS the buttons stay hidden and every card shows.
JS = """
const bar = document.querySelector('.filters');
if (bar) {
  bar.hidden = false;
  bar.addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    for (const x of bar.querySelectorAll('button')) x.setAttribute('aria-pressed', x === b);
    for (const c of document.querySelectorAll('.item')) c.hidden = b.dataset.f !== 'all' && c.dataset.v !== b.dataset.f;
  });
}
"""

ORDER = ["worse", "repaired", "cant_tell", "same"]  # worst news first; no verdict and failed verdicts after
LABEL = {"worse": "Worse", "repaired": "Repaired", "cant_tell": "Can't tell", "same": "Same", "none": "No verdict"}


def kind(r):
    v = r["verdict"]
    return "none" if v is None or "error" in v else v["verdict"]


def pages_text(pages):
    return ("page " if len(pages) == 1 else "pages ") + ", ".join(str(p) for p in pages)


def link_img(src, alt):
    """The image, as a plain link to the full-size file. Lazy, so a long list doesn't load all at once."""
    return f'<a href="{e(src)}" target="_blank" rel="noopener"><img src="{e(src)}" alt="{e(alt)}" loading="lazy"></a>'


def grid(rows, label, alt):
    """rows: dicts with name, image (or None for an unreadable photo)."""
    if not rows:
        return '<p class="none">None.</p>'
    cells = "".join(f'<figure>{link_img(r["image"], alt(r)) if r["image"] else "<div class=none>no image</div>"}'
                    f'<figcaption>{e(label(r))}</figcaption></figure>' for r in rows)
    return f'<div class="grid">{cells}</div>'


def section(title, rows, body, open_=True):
    return f'<details{" open" if open_ and rows else ""}><summary>{e(title)} ({len(rows)})</summary>{body}</details>'


def card(r, photos, pages):
    old, v, k = photos[r["report_photo"]], r["verdict"], kind(r)
    if k == "none":
        verdict = f'<p class="reason"><span class="v none">No verdict</span> {e(v["error"]) if v else "skipped"}</p>'
        same = ""
    else:
        verdict = f'<p class="reason"><span class="v {k}">{LABEL[k]}</span> {e(v["reason"])}</p>'
        same = f"same item: {e(v['same_item'])} &middot; "
    pg = "".join(f'<figure>{link_img(pages[str(p)], f"Report page {p}")}<figcaption>Report page {p}</figcaption></figure>'
                 for p in old["pages"] if str(p) in pages)
    return (f'<article class="item {k}" data-v="{k}"><h3>{e(old["id"])} ({e(pages_text(old["pages"]))}) replaced by {e(r["name"])}</h3>{verdict}'
            f'<p class="facts">{same}match score {r["score"]:.2f} &middot; new photo dated {e(r["date"][:10])}</p>'
            f'<div class="imgs"><figure>{link_img(old["path"], f"Old photo {old["id"]} from the report")}<figcaption>Old (in the report)</figcaption></figure>'
            f'<figure>{link_img(r["image"], f"New photo {r["name"]}")}<figcaption>New</figcaption></figure></div>'
            f'<div class="pages">{pg}</div></article>')


def write_report(results, path):
    photos = {p["id"]: p for p in results["report"]["photos"]}
    st, rep = results["settings"], results["replaced"]
    n = {k: sum(kind(r) == k for r in rep) for k in LABEL}
    stats = [("Replaced", len(rep)), *((LABEL[k], n[k]) for k in ORDER), *([("No verdict", n["none"])] if n["none"] else []),
             ("Set aside", len(results["set_aside"])), ("No match", len(results["no_match"])),
             ("Report photos with no new photo", len(results["no_new_photo"]))]
    summary = "".join(f"<li><b>{c}</b><span>{e(t)}</span></li>" for t, c in stats)
    filters = "".join(f'<button type="button" data-f="{k}" aria-pressed="{str(k == "all").lower()}">{e(t)} ({c})</button>'
                      for k, t, c in [("all", "All", len(rep)), *((k, LABEL[k], n[k]) for k in ORDER + ["none"] if n[k] or k != "none")])
    cards = "".join(card(r, photos, results["pages"]) for r in sorted(rep, key=lambda r: (ORDER + ["none"]).index(kind(r))))
    no_new = [{**photos[i], "name": i, "image": photos[i]["path"]} for i in results["no_new_photo"]]
    parts = [f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><link rel=icon href='data:,'>"
             f"<title>Re-Walk report: {e(results['pdf'])}</title><style>{CSS}</style><main>",
             '<a class="back" href="../../">&larr; All runs</a>',
             f"<h1>Re-Walk report</h1><dl class=meta><dt>Report</dt><dd>{e(results['pdf'])}</dd>"
             f"<dt>Report date</dt><dd>{e(results['report_date'])}</dd><dt>Run date</dt><dd>{e(results['created'].replace('T', ' '))}</dd>"
             f"<dt>Options</dt><dd>embedder {e(st['embedder'])}, picker {e(st['picker'])}, verdicts {'on' if st['verdicts'] else 'off'}</dd></dl>",
             '<p class="note"><b>Some images may be AI-edited.</b> They can show made-up damage or repairs.</p>',
             f'<ul class="summary" aria-label="Summary">{summary}</ul>',
             f"<h2>Replaced photos ({len(rep)})</h2>",
             f'<div class="filters" role="group" aria-label="Filter by verdict" hidden>{filters}</div>' if rep else '<p class="none">None.</p>',
             cards,
             section("Set aside", results["set_aside"], grid(results["set_aside"], lambda r: f"{r['name']}: {r['reason']}", lambda r: r["name"])),
             section("No match", results["no_match"], grid(results["no_match"], lambda r: f"{r['name']} ({r['score']:.2f})", lambda r: r["name"])),
             section("Newer photo found", results["newer_found"],
                     grid(results["newer_found"], lambda r: f"{r['name']} for {r['report_photo']}", lambda r: r["name"])),
             # ponytail: hundreds of these, so closed by default; lazy images keep the page light.
             section("Report photos with no new photo", no_new, grid(no_new, lambda r: f"{r['id']} ({pages_text(r['pages'])})",
                                                                      lambda r: f"Report photo {r['id']}"), open_=False),
             f"</main><script>{JS}</script>"]
    path.write_text("\n".join(parts), encoding="utf-8")
