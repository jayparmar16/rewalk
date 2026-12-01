"""Write report.html (one static file, relative image paths, no external resources) from a results dict."""
import json
from html import escape as e

from .verdict import VERDICT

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
.v.same{background:#4b5563}.v.worse{background:#b91c1c}.v.repaired{background:#15803d}.v.cant_tell{background:#b45309}.v.none{background:#4b5563;color:#fff}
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
.item h3 small{font-weight:400;color:var(--muted);font-size:.8rem;margin-left:.4rem}
.flags{background:var(--note);color:var(--notefg);padding:.3rem .7rem;border-radius:6px;margin:.4rem 0;font-size:.9rem}
.item details{margin:.6rem 0}
.rtext{white-space:pre-wrap;font:inherit;font-size:.9rem;margin:.2rem 0 .6rem;overflow-wrap:anywhere}
.cands{display:flex;flex-wrap:wrap;gap:.8rem;padding:.4rem 0}
.cand{margin:0;width:150px}.cand img{width:100%;height:100px;object-fit:cover;border:1px solid var(--line);border-radius:4px;display:block}
.cand.chosen img{outline:3px solid var(--accent)}.cand.picked img{outline:3px solid #15803d}
.cand .pk{display:none;color:#15803d;font-weight:700}.cand.picked .pk{display:inline}
.small{font-size:.85rem;color:var(--muted)}
.rhead{display:flex;flex-wrap:wrap;align-items:center;gap:1rem;margin:1rem 0}
.rev button,button.rev,.rev select,.rev textarea,.btn{font:inherit;padding:.3rem .8rem;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:6px}
.rev button,button.rev,.rev select,.btn{cursor:pointer;min-height:2.2rem}
.btn{text-decoration:none;display:inline-block}
.rev textarea{width:100%;display:block;margin:.3rem 0}
.rctl{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;margin:.4rem 0}
.rstate{margin:.4rem 0}.rmsg{color:#b91c1c;font-weight:600}
.item.reviewed{box-shadow:0 0 0 2px #15803d55}
@media(max-width:600px){.imgs{grid-template-columns:1fr}dl.meta{grid-template-columns:1fr}}
@media print{body{background:#fff;color:#000}.filters,.back,.rctl,.rev textarea,.rhead a{display:none}.item{border-color:#999}.imgs img{max-height:9cm}.v{border:1px solid #000}}
"""

# Without JS the buttons stay hidden and every card shows. The review controls (.rev) stay hidden unless the app answers
# for this run, so a report opened from disk or made by the CLI works as before. Server text goes in with textContent only.
JS = r"""
const $ = (id) => document.getElementById(id);
const bar = document.querySelector('.filters');
if (bar) {
  bar.hidden = false;
  bar.addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    for (const x of bar.querySelectorAll('button')) x.setAttribute('aria-pressed', x === b);
    const f = b.dataset.f;
    for (const c of document.querySelectorAll('.item')) c.hidden = f !== 'all' && (f === 'flag' ? c.dataset.flag !== '1' : c.dataset.v !== f);
  });
}

const run = /^\/runs\/([^/]+)\/report\.html$/.exec(location.pathname);
const cards = [...document.querySelectorAll('.item')];
let reviews = {};

function paint(c) {
  const r = reviews[c.dataset.id], st = c.querySelector('.rstate');
  c.classList.toggle('reviewed', !!r);
  for (const f of c.querySelectorAll('.cand')) f.classList.toggle('picked', !!r && r.match === f.dataset.c);
  c.querySelector('textarea').value = r ? r.note || '' : '';
  st.replaceChildren();
  if (!r) { st.textContent = 'Not reviewed yet.'; return; }
  if (r.status === 'accepted') st.append('Accepted.');
  else if (r.status === 'changed') {
    const b = document.createElement('span');
    b.className = 'v ' + (LABEL[r.verdict] ? r.verdict : 'none');
    b.textContent = LABEL[r.verdict] || r.verdict;
    st.append('Reviewer verdict: ', b, r.verdict === c.dataset.v || c.dataset.v === 'none' ? '' : ' (the AI said ' + LABEL[c.dataset.v] + ')');
  } else st.append('Wrong match' + (r.match === 'none' ? ': no report photo fits.' : r.match ? ': re-picked ' + r.match + '. The AI verdict was for the first match.' : '.'));
  st.append(' Saved ' + (r.at || '').replace('T', ' ') + '.');
}

function count() {
  $('rcount').textContent = cards.filter((c) => reviews[c.dataset.id]).length + ' of ' + cards.length + ' reviewed';
}

async function send(c, body) {
  const msg = c.querySelector('.rmsg'), id = c.dataset.id;
  msg.textContent = '';
  const res = await fetch('/api/runs/' + run[1] + '/review', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ report_photo: id, note: c.querySelector('textarea').value, ...body }),
  }).catch(() => null);
  if (!res || !res.ok) {
    const d = res && (await res.json().catch(() => ({}))).detail;
    msg.textContent = typeof d === 'string' ? d : 'Could not save.';
    return;
  }
  const saved = await res.json();
  if (body.status === 'clear') delete reviews[id]; else reviews[id] = saved;
  paint(c);
  count();
}

if (run) {
  document.addEventListener('click', (ev) => {
    const b = ev.target.closest('button[data-act]'), c = b && b.closest('.item');
    if (!c) return;
    const a = b.dataset.act, r = reviews[c.dataset.id];
    if (a === 'accept') send(c, { status: 'accepted' });
    else if (a === 'wrong') send(c, { status: 'wrong_match', match: r && r.status === 'wrong_match' ? r.match : undefined });
    else if (a === 'pick') send(c, { status: 'wrong_match', match: b.dataset.m });
    else if (a === 'clear') send(c, { status: 'clear' });
    else if (r) send(c, { status: r.status, verdict: r.verdict, match: r.match });  // save: the note, with the choice already made
    else c.querySelector('.rmsg').textContent = 'Choose Accept, a new verdict or Wrong match first.';
  });
  document.addEventListener('change', (ev) => {
    const s = ev.target.closest('select[data-act]'), c = s && s.closest('.item');
    if (c && s.value) { send(c, { status: 'changed', verdict: s.value }); s.value = ''; }
  });
  fetch('/api/runs/' + run[1] + '/review').then((r) => (r.ok ? r.json() : Promise.reject())).then((data) => {
    if (!data || typeof data !== 'object') return;
    reviews = data;
    for (const x of document.querySelectorAll('.rev')) x.hidden = false;
    $('csv').href = '/api/runs/' + run[1] + '/export.csv';
    cards.forEach(paint);
    count();
  }).catch(() => {});
}
"""

TEXT_CHARS = 600  # how much of the page text a card shows
ORDER = ["worse", "repaired", "cant_tell", "same"]  # worst news first; no verdict and failed verdicts after
LABEL = {"worse": "Worse", "repaired": "Repaired", "cant_tell": "Can't tell", "same": "Same", "none": "No verdict"}


def usage_text(u):
    """"26 AI calls, 35k tokens, $0.0057, 2 min" """
    tokens, secs = u["tokens_in"] + u["tokens_out"], u["run_seconds"]
    parts = [f"{u['calls']} AI calls" if u["calls"] else "no AI calls"]
    if u["calls"]:
        parts += [f"{tokens / 1000:.0f}k tokens" if tokens >= 1000 else f"{tokens} tokens", f"${u['dollars']:.4f}"]
    return ", ".join(parts + [f"{secs} s" if secs < 90 else f"{round(secs / 60)} min"])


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


def why_match(r, photos):
    """The 5 candidates (the closest report photos by look) with their scores; the AI's pick is outlined, a reviewer's pick turns green."""
    cands = "".join(
        f'<figure class="cand{" chosen" if t["id"] == r["report_photo"] else ""}" data-c="{e(t["id"])}">{link_img(photos[t["id"]]["path"], "Candidate " + t["id"])}'
        f'<figcaption>{e(t["id"])} &middot; {t["score"]:.2f}{" <b>AI pick</b>" if t["id"] == r["report_photo"] else ""}<span class="pk"> Your pick</span>'
        f'<br><span class="small">{e(photos[t["id"]].get("caption", ""))}</span>'
        f'<button type="button" class="rev" data-act="pick" data-m="{e(t["id"])}" hidden>Use this one</button></figcaption></figure>'
        for t in r["top"] if t["id"] in photos)
    return (f'<details><summary>Why this match</summary><p class="small">The 5 report photos that look most like the new one '
            f'(similarity, higher is closer).</p><div class="cands">{cands}</div>'
            f'<button type="button" class="rev" data-act="pick" data-m="none" hidden>None of these</button>'
            f'<p class="small rev" hidden>A new pick does not re-run the verdict: the AI verdict was for the first match.</p></details>')


def review_box():
    options = "".join(f'<option value="{k}">{e(LABEL[k])}</option>' for k in VERDICT)
    return ('<div class="rev" hidden><p class="rstate" aria-live="polite"></p><div class="rctl">'
            '<button type="button" data-act="accept">Accept</button>'
            f'<select data-act="verdict" aria-label="Change the verdict"><option value="">Change verdict to...</option>{options}</select>'
            '<button type="button" data-act="wrong">Wrong match</button><button type="button" data-act="clear">Clear review</button></div>'
            '<label class="small">Note<textarea rows="2" maxlength="2000"></textarea></label>'
            '<div class="rctl"><button type="button" data-act="save">Save note</button><span class="rmsg" role="alert"></span></div></div>')


def card(r, photos, pages):
    old, v, k = photos[r["report_photo"]], r["verdict"], kind(r)
    if k == "none":
        verdict = f'<p class="reason"><span class="v none">No verdict</span> {e(v["error"]) if v else "skipped"}</p>'
        same = ""
    else:
        verdict = f'<p class="reason"><span class="v {k}">{LABEL[k]}</span> {e(v["reason"])}</p>'
        same = f"same item: {e(v['same_item'])} &middot; "
    flags = r.get("flags", [])
    pg = "".join(f'<figure>{link_img(pages[str(p)], f"Report page {p}")}<figcaption>Report page {p}</figcaption></figure>'
                 for p in old["pages"] if str(p) in pages)
    text = "\n".join(ln.strip() for ln in old.get("text", "").splitlines() if ln.strip())[:TEXT_CHARS]
    return (f'<article class="item {k}" data-v="{k}" data-id="{e(old["id"])}"{" data-flag=1" if flags else ""}>'
            f'<h3>{e(old.get("caption") or old["id"])} <small>{e(old["id"])} ({e(pages_text(old["pages"]))})</small></h3>{verdict}'
            + (f'<p class="flags"><b>Needs review:</b> {e("; ".join(flags))}</p>' if flags else "")
            + f'<p class="facts">{same}replaced by {e(r["name"])} &middot; match score {r["score"]:.2f} &middot; new photo dated {e(r["date"][:10])}</p>'
            f'<div class="imgs"><figure>{link_img(old["path"], f"Old photo {old["id"]} from the report")}<figcaption>Old (in the report)</figcaption></figure>'
            f'<figure>{link_img(r["image"], f"New photo {r["name"]}")}<figcaption>New</figcaption></figure></div>'
            f'<div class="pages">{pg}</div>'
            + (why_match(r, photos) if r.get("top") else "")
            + (f'<details><summary>Report text</summary><pre class="rtext">{e(text)}</pre></details>' if text else "")
            + review_box() + '</article>')


def write_report(results, path):
    photos = {p["id"]: p for p in results["report"]["photos"]}
    st, rep = results["settings"], results["replaced"]
    n = {k: sum(kind(r) == k for r in rep) for k in LABEL}
    stats = [("Replaced", len(rep)), *((LABEL[k], n[k]) for k in ORDER), *([("No verdict", n["none"])] if n["none"] else []),
             ("Set aside", len(results["set_aside"])), ("No match", len(results["no_match"])),
             ("Report photos with no new photo", len(results["no_new_photo"]))]
    summary = "".join(f"<li><b>{c}</b><span>{e(t)}</span></li>" for t, c in stats)
    flagged = sum(bool(r.get("flags")) for r in rep)
    filters = "".join(f'<button type="button" data-f="{k}" aria-pressed="{str(k == "all").lower()}">{e(t)} ({c})</button>'
                      for k, t, c in [("all", "All", len(rep)), *([("flag", "Needs review", flagged)] if flagged else []),
                                      *((k, LABEL[k], n[k]) for k in ORDER + ["none"] if n[k] or k != "none")])
    # worst verdict first; within one verdict, the ones flagged for review first (sorted() keeps the rest in order)
    cards = "".join(card(r, photos, results["pages"])
                    for r in sorted(rep, key=lambda r: ((ORDER + ["none"]).index(kind(r)), not r.get("flags"))))
    no_new = [{**photos[i], "name": i, "image": photos[i]["path"]} for i in results["no_new_photo"]]
    parts = [f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><link rel=icon href='data:,'>"
             f"<title>Re-Walk report: {e(results['pdf'])}</title><style>{CSS}</style><main>",
             '<a class="back" href="../../">&larr; All runs</a>',
             f"<h1>Re-Walk report</h1><dl class=meta><dt>Report</dt><dd>{e(results['pdf'])}</dd>"
             f"<dt>Report date</dt><dd>{e(results['report_date'])}</dd><dt>Run date</dt><dd>{e(results['created'].replace('T', ' '))}</dd>"
             f"<dt>Options</dt><dd>embedder {e(st['embedder'])}, picker {e(st['picker'])}, verdicts {'on' if st['verdicts'] else 'off'}</dd>"
             + (f"<dt>AI use</dt><dd>{e(usage_text(results['usage']))}</dd>" if "usage" in results else "") + "</dl>",
             '<p class="note"><b>Some images may be AI-edited.</b> They can show made-up damage or repairs.</p>',
             f'<ul class="summary" aria-label="Summary">{summary}</ul>',
             '<div class="rhead rev" hidden><b id="rcount"></b><a class="btn" id="csv" href="#" download>Download CSV</a></div>',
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
             f"</main><script>const LABEL = {json.dumps(LABEL)};{JS}</script>"]
    path.write_text("\n".join(parts), encoding="utf-8")
