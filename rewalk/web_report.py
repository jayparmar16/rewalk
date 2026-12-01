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
.tabs{display:flex;gap:.5rem;margin:1rem 0}
.tabs button,.chip{font:inherit;padding:.35rem 1rem;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:999px;cursor:pointer}
.tabs button[aria-pressed=true],.chip[aria-pressed=true]{background:var(--btn);border-color:var(--btn);color:#fff;font-weight:600}
.pbar{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem 1rem;margin:.6rem 0}
.pbar progress{flex:1 1 8rem;max-width:20rem;height:.8rem}
.strip{display:flex;flex-wrap:wrap;gap:.35rem;padding:.3rem 0 .6rem;margin:0}
.chip{padding:.2rem .6rem;font-size:.85rem;white-space:nowrap;flex:none}
.pdfbar{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem 1rem;margin:.4rem 0 .8rem}
.pdfbar button{font:inherit;padding:.4rem 1rem;border:1px solid var(--btn);background:var(--btn);color:#fff;border-radius:6px;cursor:pointer;font-weight:600}
.pdfbar button:disabled{background:var(--card);color:var(--muted);border-color:var(--line);cursor:not-allowed;font-weight:400}
.pgrid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:1rem;align-items:start}
.pagebox{position:relative;max-width:calc((100vh - 1rem)*var(--ar,.77));border:1px solid var(--line);border-radius:4px;background:#fff}
.pagebox img{width:100%;height:auto;display:block}
.pgleft{position:sticky;top:.5rem}
.ol{position:absolute;border:2px solid #d97706;box-sizing:border-box;cursor:pointer;background:#d9770622}
.ol b{position:absolute;left:-2px;top:-2px;background:#d97706;color:#fff;font-size:.75rem;line-height:1.2;padding:0 .35rem}
.ol[data-s=ok]{border-color:#15803d;background:#15803d22}.ol[data-s=ok] b{background:#15803d}
.ol[data-s=kept],.ol[data-s=pick]{border-color:#6b7280;background:#6b728022}.ol[data-s=kept] b,.ol[data-s=pick] b{background:#6b7280}
.ol.sel{border-width:4px}
.pn{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:1rem;margin:0 0 1rem}
.pn.sel{box-shadow:0 0 0 3px var(--accent)}
.pn h3{font-size:1rem;margin:0 0 .4rem;overflow-wrap:anywhere}
.pn h3 .num{display:inline-block;background:var(--btn);color:#fff;border-radius:4px;padding:0 .45rem;margin-right:.4rem}
.pn .imgs img{max-height:45vh}
.stat{display:inline-block;padding:.1rem .7rem;border-radius:999px;color:#fff;font-weight:700;font-size:.9rem;margin-right:.4rem}
.stat.todo{background:#b45309}.stat.ok{background:#15803d}.stat.kept,.stat.pick{background:#4b5563}
kbd{font:inherit;font-size:.75rem;border:1px solid var(--line);border-radius:3px;padding:0 .25rem;margin-left:.3rem;opacity:.8}
@media(max-width:800px){.pgrid{grid-template-columns:1fr}.pgleft{position:static}}
@media(max-width:600px){.imgs{grid-template-columns:1fr}dl.meta{grid-template-columns:1fr}}
@media print{body{background:#fff;color:#000}.filters,.back,.rctl,.rev textarea,.rhead a,.tabs,.pbar,.strip,.pdfbar{display:none}.item{border-color:#999}.imgs img{max-height:9cm}.v{border:1px solid #000}}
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
const panels = [...document.querySelectorAll('.pn')];
const pgs = [...document.querySelectorAll('.pg')];
const chips = [...document.querySelectorAll('.chip')];
const both = [...cards, ...panels];
let reviews = {}, ready = false, cur = 0, curPanel = null, made = null;

function paint(c) {
  const r = reviews[c.dataset.id], st = c.querySelector('.rstate');
  c.classList.toggle('reviewed', !!r);
  for (const f of c.querySelectorAll('.cand')) f.classList.toggle('picked', !!r && r.match === f.dataset.c);
  c.querySelector('textarea').value = r ? r.note || '' : '';
  st.replaceChildren();
  if (c.classList.contains('pn')) return paintPanel(c, r, st);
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

// A page panel: Approved (accepted, or the verdict was changed), Re-picked (another report photo), Kept (no report photo fits, or a wrong match with no pick).
function paintPanel(c, r, st) {
  const k = !r ? 'todo' : r.status === 'accepted' || r.status === 'changed' ? 'ok' : r.match && r.match !== 'none' ? 'pick' : 'kept';
  c.dataset.s = k;
  const b = document.createElement('span');
  b.className = 'stat ' + k;
  b.textContent = { todo: 'Not decided', ok: 'Approved', pick: 'Re-picked', kept: 'Kept' }[k];
  st.append(b);
  if (r) {
    const f = r.match && [...c.querySelectorAll('.cand')].find((x) => x.dataset.c === r.match);
    st.append(r.status === 'changed' ? 'Verdict changed to ' + (LABEL[r.verdict] || r.verdict) + '. ' : '',
      k === 'pick' ? 'The new photo goes to ' + r.match + (f ? ' (' + f.querySelector('.small').textContent + ')' : '') + '. The AI verdict was for the first match. ' : '',
      k === 'kept' ? 'The old photo stays. ' : '', 'Saved ' + (r.at || '').replace('T', ' ') + '.');
  }
  for (const o of document.querySelectorAll('.ol')) if (o.dataset.id === c.dataset.id) o.dataset.s = k;
}

function count() {
  $('rcount').textContent = cards.filter((c) => reviews[c.dataset.id]).length + ' of ' + cards.length + ' reviewed';
}

function select(p) {
  curPanel = p;
  for (const x of panels) x.classList.toggle('sel', x === p);
  for (const o of document.querySelectorAll('.ol')) o.classList.toggle('sel', !!p && o.dataset.id === p.dataset.id);
}

function show(i, scroll) {
  if (!pgs.length) return;
  cur = Math.max(0, Math.min(pgs.length - 1, i));
  pgs.forEach((s, k) => { s.hidden = k !== cur; });
  chips.forEach((b, k) => b.setAttribute('aria-pressed', k === cur));
  const ps = [...pgs[cur].querySelectorAll('.pn')];
  select(ps.find((p) => !reviews[p.dataset.id]) || ps[0]);
  if (scroll) window.scrollTo({ top: pgs[cur].getBoundingClientRect().top + window.scrollY - 8 });  // the page title: the whole page image is in view
}

function nextUndecided() {
  const at = panels.indexOf(curPanel);
  const p = panels.slice(at + 1).concat(panels.slice(0, at + 1)).find((x) => !reviews[x.dataset.id]);
  if (!p) return;
  show(pgs.indexOf(p.closest('.pg')), true);
  select(p);
  p.scrollIntoView({ block: 'nearest' });
}

function refresh() {
  if (!pgs.length) return;
  const done = panels.filter((p) => reviews[p.dataset.id]).length, left = panels.length - done;
  $('pcount').textContent = ready ? done + ' of ' + panels.length + ' decided' : panels.length + ' photos to review';
  $('pbar').max = panels.length;
  $('pbar').value = done;
  chips.forEach((b, k) => {
    const all = [...pgs[k].querySelectorAll('.pn')].every((p) => reviews[p.dataset.id]);
    b.textContent = 'p' + b.dataset.page + (ready ? (all ? ' ✓' : ' ●') : '');
  });
  if (!ready) return;
  $('mk').disabled = left > 0;
  const at = Object.values(reviews).reduce((m, r) => (r.at > m ? r.at : m), '');
  const msg = $('mkmsg');
  msg.replaceChildren();
  if (left > 0) msg.textContent = left + (left === 1 ? ' photo' : ' photos') + ' still to decide';
  else if (!made || !made.at) msg.textContent = 'All decided.';
  else msg.textContent = 'Made from ' + made.photos + ' approved ' + (made.photos === 1 ? 'photo' : 'photos') + ' at ' + made.at.replace('T', ' ') + (at > made.at ? '. Decisions changed since: make it again.' : '.');
  const dl = $('dl');
  dl.hidden = !(made && made.at);
  dl.href = '/api/runs/' + run[1] + '/report_updated.pdf';
}

async function send(c, body) {
  const msg = c.querySelector('.rmsg'), id = c.dataset.id;
  msg.textContent = '';
  const { keepNote, ...rest } = body;
  const res = await fetch('/api/runs/' + run[1] + '/review', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ report_photo: id, note: c.querySelector('textarea').value, ...rest }),
  }).catch(() => null);
  if (!res || !res.ok) {
    const d = res && (await res.json().catch(() => ({}))).detail;
    msg.textContent = typeof d === 'string' ? d : 'Could not save.';
    return;
  }
  const saved = await res.json();
  if (body.status === 'clear') delete reviews[id]; else reviews[id] = saved;
  both.filter((x) => x.dataset.id === id).forEach(paint);
  count();
  refresh();
  if (c === curPanel && body.status !== 'clear' && !keepNote) {  // on to the next photo on this page that still needs a decision
    const next = [...pgs[cur].querySelectorAll('.pn')].find((p) => !reviews[p.dataset.id]);
    if (next) select(next);
  }
}

function decide(key) {  // the keys A and K
  if (!ready || !curPanel) return;
  send(curPanel, key === 'a' ? { status: 'accepted' } : { status: 'wrong_match', match: 'none' });
}

function setTab(name) {
  for (const t of ['pages', 'over']) {
    const el = $('tab-' + t);
    if (el) el.hidden = t !== name;
  }
  for (const b of document.querySelectorAll('.tabs button')) b.setAttribute('aria-pressed', b.dataset.tab === name);
}

async function makePdf() {
  const msg = $('mkmsg');
  $('mk').disabled = true;
  msg.textContent = 'Making the PDF...';
  const res = await fetch('/api/runs/' + run[1] + '/pdf', { method: 'POST' }).catch(() => null);
  const d = res ? await res.json().catch(() => ({})) : {};
  if (!res || !res.ok) {
    refresh();
    msg.textContent = typeof d.detail === 'string' ? d.detail : 'Could not make the PDF.';
    return;
  }
  made = d;
  refresh();
  if (d.skipped && d.skipped.length) msg.append(' Notes: ' + d.skipped.join(' '));
}

document.addEventListener('click', (ev) => {
  const t = ev.target.closest('.tabs button');
  if (t) return setTab(t.dataset.tab);
  const chip = ev.target.closest('.chip');
  if (chip) return show(chips.indexOf(chip), true);
  const ol = ev.target.closest('.ol');
  if (ol) {
    const p = panels.find((x) => x.dataset.id === ol.dataset.id);
    select(p);
    return p.scrollIntoView({ block: 'nearest' });
  }
  const pn = ev.target.closest('.pn');
  if (pn) select(pn);
  if (ev.target.closest('#next')) return nextUndecided();
  if (ev.target.closest('#mk')) return makePdf();
  const b = ev.target.closest('button[data-act]'), c = b && b.closest('.item, .pn');
  if (!c || !run) return;
  const a = b.dataset.act, r = reviews[c.dataset.id];
  if (a === 'accept') send(c, { status: 'accepted' });
  else if (a === 'keep') send(c, { status: 'wrong_match', match: 'none' });
  else if (a === 'notthis') { const d = c.querySelector('details'); d.open = true; d.scrollIntoView({ block: 'nearest' }); }
  else if (a === 'wrong') send(c, { status: 'wrong_match', match: r && r.status === 'wrong_match' ? r.match : undefined });
  else if (a === 'pick') send(c, { status: 'wrong_match', match: b.dataset.m });
  else if (a === 'clear') send(c, { status: 'clear' });
  else if (r) send(c, { status: r.status, verdict: r.verdict, match: r.match, keepNote: true });  // save: the note, with the choice already made
  else c.querySelector('.rmsg').textContent = 'Choose Approve, Keep, a new verdict or Wrong match first.';
});

document.addEventListener('change', (ev) => {
  const s = ev.target.closest('select[data-act]'), c = s && s.closest('.item');
  if (run && c && s.value) { send(c, { status: 'changed', verdict: s.value }); s.value = ''; }
});

document.addEventListener('keydown', (ev) => {
  const tab = $('tab-pages');
  if (!tab || tab.hidden || ev.ctrlKey || ev.altKey || ev.metaKey || ev.target.closest('input,textarea,select,[contenteditable]')) return;
  const k = ev.key.toLowerCase();
  if (k === 'arrowleft') show(cur - 1, true);
  else if (k === 'arrowright') show(cur + 1, true);
  else if (k === 'a' || k === 'k') decide(k);
  else return;
  ev.preventDefault();
});

if (pgs.length) show(0);
refresh();
if (run) {
  fetch('/api/runs/' + run[1] + '/review').then((r) => (r.ok ? r.json() : Promise.reject())).then(async (data) => {
    if (!data || typeof data !== 'object') return;
    reviews = data;
    ready = true;
    made = await fetch('/api/runs/' + run[1] + '/pdf').then((r) => (r.ok ? r.json() : null)).catch(() => null);
    for (const x of document.querySelectorAll('.rev')) x.hidden = false;
    $('csv').href = '/api/runs/' + run[1] + '/export.csv';
    both.forEach(paint);
    count();
    refresh();
    if (pgs.length) {
      setTab('pages');
      const first = pgs.findIndex((s) => [...s.querySelectorAll('.pn')].some((p) => !reviews[p.dataset.id]));
      show(first < 0 ? 0 : first);
    }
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


def verdict_html(r):
    """(the verdict line, "same item: yes - " or "")"""
    v, k = r["verdict"], kind(r)
    if k == "none":
        return f'<p class="reason"><span class="v none">No verdict</span> {e(v["error"]) if v else "skipped"}</p>', ""
    return f'<p class="reason"><span class="v {k}">{LABEL[k]}</span> {e(v["reason"])}</p>', f"same item: {e(v['same_item'])} &middot; "


def card(r, photos, pages):
    old, v, k = photos[r["report_photo"]], r["verdict"], kind(r)
    verdict, same = verdict_html(r)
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


def panel(r, photos, n, year):
    """One replaced photo on its page: the reference (old) photo next to the new one, the verdict, and the page buttons."""
    old, flags = photos[r["report_photo"]], r.get("flags", [])
    verdict, same = verdict_html(r)
    also = f'<p class="small">Also on pages {e(", ".join(str(p) for p in old["pages"][1:]))}</p>' if len(old["pages"]) > 1 else ""
    return (f'<article class="pn" data-id="{e(old["id"])}" data-s="todo">'
            f'<h3><span class="num">{n}</span>{e(old.get("caption") or old["id"])} <small>{e(old["id"])}</small></h3>{also}{verdict}'
            + (f'<p class="flags"><b>Needs review:</b> {e("; ".join(flags))}</p>' if flags else "")
            + f'<p class="facts">{same}match score {r["score"]:.2f}</p>'
            f'<div class="imgs"><figure>{link_img(old["path"], f"Reference photo {old["id"]} from the report")}'
            f'<figcaption><b>In the report, {e(year)}</b></figcaption></figure>'
            f'<figure>{link_img(r["image"], f"New photo {r["name"]}")}<figcaption><b>New, {e(r["date"][:10])}</b> &middot; {e(r["name"])}</figcaption></figure></div>'
            '<div class="rev" hidden><p class="rstate" aria-live="polite"></p><div class="rctl">'
            '<button type="button" data-act="accept">Approve<kbd>A</kbd></button><button type="button" data-act="keep">Keep old photo<kbd>K</kbd></button>'
            '<button type="button" data-act="notthis">Not this one</button><button type="button" data-act="clear">Undo</button></div>'
            + (why_match(r, photos) if r.get("top") else "")
            + '<label class="small">Note<textarea rows="2" maxlength="2000"></textarea></label>'
            '<div class="rctl"><button type="button" data-act="save">Save note</button><span class="rmsg" role="alert"></span></div></div></article>')


def pages_view(results, photos):
    """The page-by-page review: only pages that have a replaced photo, in page order. A photo is on the first page it is printed on."""
    by_page = {}
    for r in results["replaced"]:
        by_page.setdefault(photos[r["report_photo"]]["pages"][0], []).append(r)
    year, sizes, pages = results["report_date"][:4], results.get("page_sizes", {}), results["pages"]
    strip = "".join(f'<button type="button" class="chip" data-page="{n}" aria-pressed="false">p{n}</button>' for n in sorted(by_page))
    sections, npg = [], results["report"].get("n_pages")
    for n in sorted(by_page):
        outlines = []
        for i, r in enumerate(by_page[n], 1):
            w, h = sizes.get(str(n), (0, 0))
            for pl in photos[r["report_photo"]].get("places", []):
                if pl["page"] == n and w and h:
                    x0, y0, x1, y1 = pl["rect"]
                    outlines.append(f'<span class="ol" data-id="{e(r["report_photo"])}" data-s="todo" style="left:{x0 / w * 100:.2f}%;top:{y0 / h * 100:.2f}%;'
                                    f'width:{(x1 - x0) / w * 100:.2f}%;height:{(y1 - y0) / h * 100:.2f}%"><b>{i}</b></span>')
        w, h = sizes.get(str(n), (0, 0))
        ar = f' style="--ar:{w / h:.4f}"' if w and h else ""
        img = f'<img src="{e(pages[str(n)])}" alt="Report page {n}">' if str(n) in pages else ""
        sections.append(f'<section class="pg" data-page="{n}" hidden><h2>Page {n} <small class="small">{f"of {npg}" if npg else ""}</small></h2>'
                        f'<div class="pgrid"><div class="pgleft"><div class="pagebox"{ar}>{img}{"".join(outlines)}</div></div>'
                        f'<div class="pright">{"".join(panel(r, photos, i, year) for i, r in enumerate(by_page[n], 1))}</div></div></section>')
    return ('<div id="tab-pages" hidden><div id="pgtop" class="pbar"><b id="pcount"></b><progress id="pbar" value="0" max="1"></progress>'
            '<button type="button" class="btn" id="next">Next undecided</button></div>'
            f'<div class="strip" id="strip" role="group" aria-label="Pages">{strip}</div>'
            '<div class="pdfbar rev" hidden><button type="button" id="mk" disabled>Make updated PDF</button><span id="mkmsg" role="status"></span>'
            '<a class="btn" id="dl" href="#" download hidden>Download updated PDF</a></div>'
            f'{"".join(sections)}</div>')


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
             *(['<nav class="tabs" aria-label="Views"><button type="button" data-tab="pages" aria-pressed="false">Pages</button>'
                '<button type="button" data-tab="over" aria-pressed="true">Overview</button></nav>', pages_view(results, photos)] if rep else []),
             '<div id="tab-over">',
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
             "</div>",
             f"</main><script>const LABEL = {json.dumps(LABEL)};{JS}</script>"]
    path.write_text("\n".join(parts), encoding="utf-8")
