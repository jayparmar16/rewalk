"""Build a local, offline HTML site that shows every test: its rules, results, charts and a per-photo browser.

Run from the repo root: `uv run python scripts/test_site.py`, then double-click `runs/test_site/index.html`.
It only READS plan.md, results/, the caches in runs/ and data/. It only WRITES under runs/test_site/ (gitignored, because the
photos are private). Nothing is sent anywhere: no network, no CDN, no API call, no model. Test 1e and Test 1f are added when their results folders exist.
"""
import csv
import hashlib
import html
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "runs" / "test_site"
SMALL, LARGE, SAME_AS_SMALL = 320, 1024, 340  # long side in px; a photo this small is used as it is
CLASSES = ["same", "worse", "repaired"]
LEVELS = ["aligned", "mild", "hard"]
PRICE = (0.10, 0.50)  # gpt-6-luna, dollars per 1M tokens in and out (scripts/test2.py)
esc = html.escape
LAST_BUILD = {}


# ---------- small helpers ----------

def read_text(p):
    p = Path(p)
    return p.read_text(encoding="utf-8-sig") if p.is_file() else ""


def read_json(p):
    try:
        return json.loads(read_text(p) or "null") or {}
    except ValueError:
        return {}


def read_csv(p):
    t = read_text(p)
    return list(csv.DictReader(t.splitlines())) if t else []


def T(v):
    return str(v).strip() == "True"


def pct(n, d):
    return f"{n}/{d} ({100 * n / d:.1f}%)" if d else "-"


def p1(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def rel(p):
    try:
        return Path(p).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return Path(p).as_posix()


# ---------- a tiny markdown renderer (headings, tables, lists, quotes, code, bold, italic, links) ----------

def inline(s):
    out = []
    for part in re.split(r"(`[^`]*`)", s):
        if len(part) > 1 and part.startswith("`") and part.endswith("`"):
            out.append(f"<code>{esc(part[1:-1])}</code>")
            continue
        part = esc(part, quote=False)
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)
        part = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", part)
        part = re.sub(r'\[([^\]]+)\]\((https?://[^)\s"]+)\)', r'<a href="\2" rel="noopener">\1</a>', part)  # ponytail: only http(s) links
        out.append(part)
    return "".join(out)


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").replace("\\|", "\x00").split("|")]


def is_sep(cells):
    return all(re.fullmatch(r":?-{2,}:?", c.replace("\x00", "")) or c == "" for c in cells) and any(cells)


def table_html(rows, cls="data"):
    cells = [split_row(r) for r in rows]
    head, body = cells[0], [c for c in cells[1:] if not is_sep(c)]
    th = "".join(f"<th>{inline(c.replace(chr(0), '|'))}</th>" for c in head)
    tb = "".join("<tr>" + "".join(f"<td>{inline(c.replace(chr(0), '|'))}</td>" for c in r) + "</tr>" for r in body)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>'


def list_html(lines):
    items = []
    for line in lines:
        m = re.match(r"(\s*)([-*]|\d+\.)\s+(.*)", line)
        if m:
            items.append([len(m.group(1)), m.group(2)[0].isdigit(), m.group(3)])
        elif line.strip() and items:
            items[-1][2] += " " + line.strip()
    out, stack = [], []
    for ind, ordered, text in items:
        while stack and ind < stack[-1][0]:
            out.append(f"</li></{stack.pop()[1]}>")
        if stack and ind == stack[-1][0]:
            out.append("</li>")
        else:
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>")
            stack.append((ind, tag))
        out.append("<li>" + inline(text))
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def md(text, shift=0):
    """Markdown to HTML. `shift` pushes every heading down that many levels."""
    lines, out, para, i = text.split("\n"), [], [], 0

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()
    while i < len(lines):
        line, s = lines[i], lines[i].strip()
        if s.startswith("```"):
            flush()
            j, code = i + 1, []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                code.append(lines[j])
                j += 1
            out.append("<pre>" + esc("\n".join(code)) + "</pre>")
            i = j + 1
        elif re.match(r"#{1,6}\s", s):
            flush()
            n = min(len(s) - len(s.lstrip("#")) + shift, 6)
            out.append(f"<h{n}>{inline(s.lstrip('#').strip())}</h{n}>")
            i += 1
        elif s.startswith("|"):
            flush()
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            out.append(table_html([x.strip() for x in lines[i:j]]))
            i = j
        elif re.match(r"\s*([-*]|\d+\.)\s+", line):
            flush()
            j, block = i, []
            while j < len(lines):
                nxt = lines[j + 1] if j + 1 < len(lines) else ""
                if re.match(r"\s*([-*]|\d+\.)\s+", lines[j]) or (lines[j].startswith("  ") and lines[j].strip()):
                    block.append(lines[j])
                elif not lines[j].strip() and (re.match(r"\s*([-*]|\d+\.)\s+", nxt) or nxt.startswith("  ")) and nxt.strip():
                    pass  # one blank line inside a list
                else:
                    break
                j += 1
            out.append(list_html(block))
            i = j
        elif s.startswith(">"):
            flush()
            j, q = i, []
            while j < len(lines) and lines[j].strip().startswith(">"):
                q.append(lines[j].strip().lstrip(">").strip())
                j += 1
            out.append("<blockquote>" + inline(" ".join(q)) + "</blockquote>")
            i = j
        elif not s:
            flush()
            i += 1
        else:
            para.append(s)
            i += 1
    flush()
    return "\n".join(out)


def parse_tables(text):
    """[{title (the last heading before it), header, rows}] for every markdown table in text."""
    out, title, lines, i = [], "", text.split("\n"), 0
    while i < len(lines):
        s = lines[i].strip()
        if re.match(r"#{1,6}\s", s):
            title = s.lstrip("#").strip()
        if s.startswith("|"):
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            cells = [split_row(x) for x in lines[i:j]]
            fix = lambda c: [x.replace("\x00", "|") for x in c]  # noqa: E731
            out.append({"title": title, "header": fix(cells[0]), "rows": [fix(c) for c in cells[1:] if not is_sep(c)]})
            i = j
        else:
            i += 1
    return out


def find_table(text, header_first=None, title_has=None, header_has=None):
    for t in parse_tables(text):
        if header_first is not None and (not t["header"] or t["header"][0] != header_first):
            continue
        if header_has and header_has not in t["header"]:
            continue
        if title_has and title_has not in t["title"]:
            continue
        return t
    return None


def section(text, prefix):
    """The body of the plan.md section whose heading starts with `prefix` (to the next heading of the same or a higher level)."""
    lines, start, level = text.split("\n"), None, 0
    fence = False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            fence = not fence
        m = re.match(r"(#{1,6})\s+(.*)", line)
        if m and not fence:
            if start is None and m.group(2).startswith(prefix):
                start, level = i + 1, len(m.group(1))
            elif start is not None and len(m.group(1)) <= level:
                return "\n".join(lines[start:i]).strip()
    return "\n".join(lines[start:]).strip() if start is not None else ""


# ---------- images: small and large JPEG copies under runs/test_site/img ----------

class Images:
    def __init__(self):
        self.info = {}  # name -> (source path, long side)

    def add(self, path):
        """(small url, large url) for a source photo, or None when it is missing or unreadable."""
        path = Path(path)
        name = hashlib.sha1(rel(path).encode()).hexdigest()[:12]
        if name not in self.info:
            try:
                with Image.open(path) as im:
                    self.info[name] = (path, max(im.size))
            except Exception:
                self.info[name] = None
        if not self.info[name]:
            return None
        long = self.info[name][1]
        return f"img/{name}_s.jpg", (f"img/{name}_s.jpg" if long <= SAME_AS_SMALL else f"img/{name}_l.jpg")

    def th(self, path, cap="", cls=""):
        """An <a><img></a> thumbnail that opens the larger copy."""
        u = self.add(path) if path else None
        if not u:
            return '<span class="missing">no image</span>'
        return f'<a class="th {cls}" href="{u[1]}" data-cap="{esc(cap)}"><img src="{u[0]}" loading="lazy" alt="{esc(cap)}"></a>'

    def write(self, out):
        """Write every image that a page asked for (skipping ones that are already up to date) and delete the ones nobody asked for."""
        d = Path(out) / "img"
        d.mkdir(parents=True, exist_ok=True)
        want = set()
        for name, v in self.info.items():
            if not v:
                continue
            src, long = v
            sizes = [("s", min(SMALL, long))] + ([] if long <= SAME_AS_SMALL else [("l", min(LARGE, long))])
            for tag, side in sizes:
                f = d / f"{name}_{tag}.jpg"
                want.add(f.name)
                if f.exists() and f.stat().st_mtime >= src.stat().st_mtime:
                    continue
                with Image.open(src) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((side, side))
                    im.save(f, "JPEG", quality=80 if tag == "l" else 76, optimize=True)
        for f in d.iterdir():
            if f.name not in want:
                f.unlink()
        return len(want)


IMGS = Images()


# ---------- inline SVG bar charts ----------

def bars(title, rows, vmax=100.0, refs=(), unit="%", note=""):
    """Horizontal bars. rows: dicts with label, value, optional lo/hi (an interval), cls (s1..s6, gray), text, tip, or {"group": "name"}.
    refs: (value, label) reference lines."""
    lw, w, bw, rh = 240, 740, 380, 26
    top = 24 if refs else 8
    y, parts = top, []
    scale = bw / vmax
    for r in rows:
        if "group" in r:
            parts.append(f'<text x="4" y="{y + 15}" class="grp">{esc(r["group"])}</text>')
            y += 22
            continue
        v = r["value"]
        x2 = lw + max(v, 0) * scale
        tip = r.get("tip") or f'{r["label"]}: {r.get("text") or format(v, ".1f") + unit}'
        g = [f"<title>{esc(tip)}</title>", f'<text x="{lw - 8}" y="{y + 16}" text-anchor="end" class="lbl">{esc(r["label"])}</text>',
             f'<rect x="{lw}" y="{y + 3}" width="{max(x2 - lw, 1.5):.1f}" height="{rh - 8}" rx="3" class="{r.get("cls", "s1")}"/>']
        end = x2
        if r.get("lo") is not None and r.get("hi") is not None:
            xl, xh, ym = lw + r["lo"] * scale, lw + r["hi"] * scale, y + rh / 2 + 1
            g += [f'<line x1="{xl:.1f}" y1="{ym}" x2="{xh:.1f}" y2="{ym}" class="ci"/>',
                  f'<line x1="{xl:.1f}" y1="{ym - 4}" x2="{xl:.1f}" y2="{ym + 4}" class="ci"/>',
                  f'<line x1="{xh:.1f}" y1="{ym - 4}" x2="{xh:.1f}" y2="{ym + 4}" class="ci"/>']
            end = max(end, xh)
        g.append(f'<text x="{end + 7:.1f}" y="{y + 16}" class="val">{esc(r.get("text") or format(v, ".1f") + unit)}</text>')
        parts.append("<g>" + "".join(g) + "</g>")
        y += rh
    height = y + (20 if unit == "%" else 6)
    back = []
    if unit == "%":
        for v in (0, 50, 100):
            x = lw + v * scale
            back.append(f'<line x1="{x:.1f}" y1="{top - 4}" x2="{x:.1f}" y2="{y}" class="gl"/><text x="{x:.1f}" y="{y + 14}" text-anchor="middle" class="gt">{v}%</text>')
    for i, (v, lab) in enumerate(refs):
        x = lw + v * scale
        anchor = "end" if i % 2 == 0 else "start"
        dx = -3 if i % 2 == 0 else 3
        back.append(f'<line x1="{x:.1f}" y1="{top - 4}" x2="{x:.1f}" y2="{y}" class="ref"/>'
                    f'<text x="{x + dx:.1f}" y="{top - 8}" text-anchor="{anchor}" class="reft">{esc(lab)}</text>')
    parts = back + parts
    svg = f'<svg viewBox="0 0 {w} {height}" role="img" aria-label="{esc(title)}">{"".join(parts)}</svg>'
    return f'<figure class="chart"><figcaption>{esc(title)}</figcaption>{svg}' + (f'<p class="note">{inline(note)}</p>' if note else "") + "</figure>"


def tiles(items):
    return '<div class="tiles">' + "".join(f'<div class="tile"><b>{esc(v)}</b><span>{inline(lab)}</span></div>' for v, lab in items) + "</div>"


def badge(kind, text):
    return f'<span class="badge {kind}">{esc(text)}</span>'


def interval(text):
    m = re.match(r"\s*([\d.]+) to ([\d.]+)", text or "")
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


# ---------- answer keys, new photos, galleries, embeddings ----------

def new_photo_path(level, photo):
    """photo is 'set_2/abc.jpg'."""
    return ROOT / "data" / ("test_set" if level == "aligned" else f"test_set_v3/{level}") / photo


_AK = {}


def answer_keys():
    """{level/set_n/file: row} from both answer keys (the edit prompt, the base photo, the old photo)."""
    if not _AK:
        for folder in ("test_set", "test_set_v3"):
            for r in read_csv(ROOT / "data" / folder / "answer_key.csv"):
                level = r.get("level") or "aligned"
                photo = r["photo"].split("/", 1)[1] if level != "aligned" else r["photo"]
                _AK[f"{level}/{photo}"] = r
    return _AK


def key_of(level, photo):
    return f"{level}/{photo}"


def parse_key(key):
    level, st, name = key.split("/", 2)
    return level, st, name


class Gallery:
    """Report-photo ids to image files, for Test 1 (the old reader's folder) or Test 1b and later (one folder per PDF)."""

    def __init__(self, kind):
        self.kind, self.cache = kind, {}

    def _load(self, folder):
        if folder not in self.cache:
            g = read_json(folder / "gallery.json")
            g = g.get("photos", []) if isinstance(g, dict) else g
            self.cache[folder] = {p["id"]: folder / p["path"] for p in g}
        return self.cache[folder]

    def path(self, gid):
        if self.kind == "t1":
            return self._load(ROOT / "runs" / "test1_cache" / "report").get(gid)
        pdf, pid = gid.split("/", 1) if "/" in gid else ("meridian_2018", gid)
        return self._load(ROOT / "runs" / "test1b_cache" / "report" / pdf).get(pid)


class Emb:
    """Cosine scores from a cached embedding file (keys = gallery ids then query keys, unit vectors)."""

    def __init__(self, path):
        self.ok = Path(path).is_file()
        if self.ok:
            z = np.load(path)
            self.idx = {k: i for i, k in enumerate(z["keys"].tolist())}
            self.vecs = z["vecs"]

    def sim(self, q, g):
        if not self.ok or q not in self.idx or g not in self.idx:
            return None
        return float(self.vecs[self.idx[q]] @ self.vecs[self.idx[g]])


def emb_or_none(path, rows, qkey, id_col, score_col, sample=8):
    """An Emb whose top-1 scores match the CSV's (checked on a few rows), else None, so we never show a wrong score."""
    e = Emb(path)
    if not e.ok:
        return None
    for r in rows[:sample]:
        s = e.sim(qkey(r), r[id_col].split(";")[0])
        if s is None or abs(s - float(r[score_col])) > 2e-3:
            return None
    return e


# ---------- the picker per-photo browser (Tests 1, 1b, 1c, 1d, 1e) ----------

def opt_chip(o, text=None):
    kind = "ok" if o["right"] else "bad" if o["right"] is False else "na"
    return f'<span class="chip {kind}" title="{esc(o["label"])}">{esc(text or o["short"])}</span>'


def cand_strip(r, letters):
    figs = []
    picks = {}
    for o in r["answers"]:
        if o.get("pick"):
            picks.setdefault(o["pick"], []).append(o)
    for i, cid in enumerate(r["cands"]):
        right = cid in r["accept"]
        s = r["scores"][i] if i < len(r["scores"]) and r["scores"][i] is not None else None
        tags = "".join(opt_chip(o) for o in picks.get(cid, []))
        rank = f"#{i + 1}" + (f" ({'ABCDE'[i]})" if letters and i < 5 else "")
        figs.append(f'<figure class="cand{" right" if right else ""}">{IMGS.th(r["resolve"](cid), cap=f"{r["key"]} candidate {cid}")}'
                    f'<figcaption><b>{rank}</b>{" <span class=rt>right</span>" if right else ""}<br><span class="mono id" title="{esc(cid)}">{esc(cid)}</span>'
                    f'{f"<br>{s:.3f}" if s is not None else ""}<div class="tags">{tags}</div></figcaption></figure>')
    return f'<div class="cands">{"".join(figs)}</div>'


def picker_tr(r, letters):
    ans = r["answers"]
    c1 = photo_cell(r)
    note = "" if r["edit"] == "decoy" or any(c in r["accept"] for c in r["cands"]) else '<p class="note">The right photo is not in these 5.</p>'
    if r["edit"] == "decoy":
        note = '<p class="note">Decoy: the right answer is "no match".</p>'
    extra = ""
    if r.get("strips"):
        extra = ('<details class="about"><summary>Other embedders\' top 5</summary>'
                 + "".join(f'<p class="small"><b>{esc(lab)}</b></p>' + cand_strip({**r, "cands": ids, "scores": sc, "answers": []}, False) for lab, ids, sc in r["strips"])
                 + "</details>")
    c2 = f'<td class="c-cands">{cand_strip(r, letters)}{note}{extra}</td>'
    rows = "".join(f'<tr><td>{esc(o["label"])}</td><td>{esc(o["text"])}</td><td>'
                   + (badge("ok", "right") if o["right"] else badge("bad", "wrong") if o["right"] is False else "") + "</td></tr>" for o in ans)
    c3 = f'<td class="c-ans"><table class="ans">{rows}</table></td>'
    res = {o["opt"]: int(o["right"]) for o in ans if o["right"] is not None}
    tok = {o["opt"]: o["token"] for o in ans if o.get("token") is not None}
    s1 = r["scores"][0] if r["scores"] and r["scores"][0] is not None else ""
    q = " ".join([r["key"], r["item"], r["edit"]] + [c for c in r["cands"]]).lower()
    attrs = (f'data-level="{r["level"]}" data-set="{r["set"]}" data-edit="{r["edit"]}" data-item="{esc(r["item"])}" data-q="{esc(q)}" '
             f'data-res="{esc(json.dumps(res))}" data-ans="{esc(json.dumps(tok))}" data-s-photo="{esc(r["key"])}" data-s-level="{LEVELS.index(r["level"]) if r["level"] in LEVELS else 9}" '
             f'data-s-edit="{r["edit"]}" data-s-item="{esc(r["item"])}" data-s-score="{s1}" data-s-right="{sum(res.values())}"')
    return f'<tr class="row" {attrs}>{c1}{c2}{c3}</tr>'


def browser(rows_html, rows_data, opts, answers, sorts, head, extra_filters=()):
    """Controls + table. rows_data: dicts with level, set, edit, item (to fill the drop-downs). opts: [(key, label)]."""
    def sel(name, label, values):
        return (f'<label>{label}<select data-f="{name}"><option value="">any</option>'
                + "".join(f'<option value="{esc(v)}">{esc(v)}</option>' if isinstance(v, str) else f'<option value="{esc(v[0])}">{esc(v[1])}</option>' for v in values) + "</select></label>")
    uniq = lambda k, order=None: sorted({r[k] for r in rows_data if r[k]}, key=(lambda x: order.index(x) if order and x in order else 99) if order else str)  # noqa: E731
    f = [sel("level", "Level", uniq("level", LEVELS)), sel("set", "Set", uniq("set")), sel("edit", "Edit type", uniq("edit", CLASSES + ["decoy"]))]
    f += [sel(n, lab, vals) for n, lab, vals in extra_filters]
    if opts:
        f += [sel("opt", "Option", opts), sel("res", "Result", [("right", "right"), ("wrong", "wrong"), ("mixed", "options disagree")]),
              sel("ans", "Answer given", answers)]
    f.append(sel("item", "Item", uniq("item")))
    so = "".join(f'<option value="{k}">{esc(lab)}</option>' for k, lab in sorts)
    ctl = (f'<div class="controls">{"".join(f)}<label>Search<input type="search" placeholder="file, item, id"></label>'
           f'<label>Sort by<select class="sortby">{so}</select></label><button type="button" class="sortdir">ascending</button>'
           f'<button type="button" class="reset">Reset</button><span class="count"></span></div>')
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    return f'<div class="browser">{ctl}<div class="tw"><table class="grid"><thead><tr>{th}</tr></thead><tbody>{"".join(rows_html)}</tbody></table></div></div>'


PICK_SORTS = [("photo", "photo"), ("level", "level"), ("edit", "edit type"), ("item", "item"), ("score", "top-1 score"), ("right", "options right")]


def picker_browser(rows, opts, letters=False, answers=None):
    """rows: list of picker row dicts. opts: [(key, label)]."""
    if not rows:
        return "<p class='note'>No per-photo data yet.</p>"
    answers = answers or (list("ABCDE") + ["none"] if letters else ["1", "2", "3", "4", "5", "none"])
    return browser([picker_tr(r, letters) for r in rows], rows, opts, answers, PICK_SORTS, ["New photo", "Candidate report photos (top 5, with scores)", "What each option answered"])


def answer_row(opt, label, short, pick, right, text, token):
    return {"opt": opt, "label": label, "short": short, "pick": pick, "right": right, "text": text, "token": token}


def rank_token(pick, cands, letters=False):
    if pick in (None, "none", ""):
        return "none"
    if pick in cands:
        i = cands.index(pick)
        return "ABCDE"[i] if letters else str(i + 1)
    return "other"


def pick_text(pick, cands, scores=None, letters=False):
    if pick in (None, "none", ""):
        return "no match"
    if pick in cands:
        i = cands.index(pick)
        return f"{'ABCDE'[i] if letters else i + 1} → {pick}"
    return f"{pick} (not in the top 5)"


# ---------- common numbers ----------

def mh(rows):
    return [r for r in rows if r["level"] != "aligned"]


def count(rows, col):
    return sum(T(r[col]) for r in rows)


def acc(rows, col):
    return count(rows, col) / len(rows) if rows else None


def parse_cutoffs(summary):
    t = find_table(summary, header_has="cutoff")
    return {r[0].split()[0]: float(r[1]) for r in t["rows"]} if t else {}


def usage_stats(records):
    """Per-call tokens in, tokens out and seconds from cache records ({_usage, calls})."""
    us = [(x["_usage"], x.get("calls", 1)) for x in records if x.get("_usage")]
    n = sum(c for _, c in us)
    if not n:
        return None
    return {"calls": n, "in": sum(u["tokens_in"] for u, _ in us) / n, "out": sum(u["tokens_out"] for u, _ in us) / n,
            "sec": sum(u["seconds"] for u, _ in us) / n, "tot_in": sum(u["tokens_in"] for u, _ in us), "tot_out": sum(u["tokens_out"] for u, _ in us)}


def dollars(tin, tout, price=PRICE):
    return (tin * price[0] + tout * price[1]) / 1e6


class Ctx:
    """What the test pages hand to the overview and the models page."""

    def __init__(self):
        self.pages, self.cards, self.embedders, self.pickers, self.verdicts = [], [], [], [], []


# ---------- page template ----------

CSS = """
:root{--bg:#f6f6f4;--surf:#fff;--ink:#16161a;--ink2:#52514e;--line:#dcdcd6;--accent:#2a6fd6;--good:#0d7a3e;--goodbg:#dff3e6;--bad:#b3261e;--badbg:#fbe3e0;--warn:#8a5a00;--warnbg:#fbefcf;--infobg:#e4ecf8;
--s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--s4:#6250d6;--s5:#e87ba4;--gray:#9a9a94;--grid:#e6e6e0}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--surf:#1d1d1c;--ink:#f0efec;--ink2:#b9b8b0;--line:#3a3a37;--accent:#6da7ec;--good:#58c98a;--goodbg:#173a26;--bad:#ff8d85;--badbg:#44201d;--warn:#e8b64a;--warnbg:#3e3010;--infobg:#1d2c44;
--s1:#3987e5;--s2:#d95926;--s3:#199e70;--s4:#9085e9;--s5:#d55181;--gray:#7b7b75;--grid:#2c2c2a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--accent)}
header.top{background:var(--surf);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
header.top nav{display:flex;flex-wrap:wrap;gap:2px 4px;padding:8px 16px;align-items:center;max-width:1500px;margin:0 auto}
header.top .brand{font-weight:700;margin-right:12px}
header.top a.nav{padding:3px 9px;border-radius:6px;text-decoration:none;color:var(--ink2);font-size:14px}
header.top a.nav:hover{background:var(--infobg)} header.top a.nav.on{background:var(--accent);color:#fff}
main{max-width:1500px;margin:0 auto;padding:16px}
h1{font-size:26px;margin:.4em 0 .2em} h2{font-size:20px;margin:1.6em 0 .5em;padding-top:.3em;border-top:1px solid var(--line)} h3{font-size:16px;margin:1.2em 0 .4em} h4{font-size:15px}
.lead{font-size:16px;color:var(--ink2);max-width:80ch}
.meta-line{color:var(--ink2);font-size:13px}
code,.mono{font-family:ui-monospace,Consolas,monospace;font-size:.88em}
pre{background:var(--surf);border:1px solid var(--line);padding:10px;overflow:auto;border-radius:6px;font-size:12.5px}
blockquote{margin:.6em 0;padding:.4em 1em;border-left:3px solid var(--accent);background:var(--infobg);border-radius:0 6px 6px 0}
details>summary{cursor:pointer;color:var(--ink2)} details.panel{background:var(--surf);border:1px solid var(--line);border-radius:8px;padding:6px 14px;margin:10px 0}
details.panel>summary{font-weight:600;font-size:16px;color:var(--ink);padding:4px 0}
.prose{max-width:110ch} .prose p,.prose li{max-width:110ch}
.tw{overflow-x:auto} table{border-collapse:collapse}
table.data{font-size:13.5px;margin:.6em 0;background:var(--surf)} table.data th,table.data td{border:1px solid var(--line);padding:4px 9px;text-align:left;vertical-align:top}
table.data th{background:var(--infobg)} table.simple td:first-child{white-space:nowrap} table.data tbody tr:nth-child(even){background:color-mix(in srgb,var(--line) 20%,transparent)}
.tiles{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0}
.tile{background:var(--surf);border:1px solid var(--line);border-radius:10px;padding:10px 14px;min-width:150px;max-width:260px;flex:1 1 170px}
.tile b{display:block;font-size:24px;line-height:1.2} .tile span{font-size:13px;color:var(--ink2)}
.badge{display:inline-block;padding:1px 9px;border-radius:12px;font-size:12.5px;font-weight:600}
.badge.ok{background:var(--goodbg);color:var(--good)} .badge.bad{background:var(--badbg);color:var(--bad)} .badge.warn{background:var(--warnbg);color:var(--warn)} .badge.info{background:var(--infobg);color:var(--accent)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(420px,100%),1fr));gap:14px}
.card{background:var(--surf);border:1px solid var(--line);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;gap:6px}
.card h3{margin:0;font-size:18px} .card .purpose{margin:0} .card ul{margin:.2em 0;padding-left:1.2em} .card .links{margin-top:auto;padding-top:6px;font-size:14px}
.chips{display:flex;flex-wrap:wrap;gap:4px} .opt{background:var(--infobg);border-radius:6px;padding:0 7px;font-size:12.5px}
.timeline{list-style:none;margin:10px 0;padding:0 0 0 18px;border-left:3px solid var(--line)}
.timeline li{position:relative;margin:0 0 12px;padding-left:14px}
.timeline li:before{content:"";position:absolute;left:-26px;top:5px;width:12px;height:12px;border-radius:50%;background:var(--gray);border:2px solid var(--bg)}
.timeline li.ok:before{background:var(--good)} .timeline li.bad:before{background:var(--bad)} .timeline li.warn:before{background:var(--warn)} .timeline li.info:before{background:var(--accent)}
.timeline .d{font-size:12.5px;color:var(--ink2)}
figure.chart{margin:12px 0;background:var(--surf);border:1px solid var(--line);border-radius:10px;padding:10px 14px;max-width:820px}
figure.chart figcaption{font-weight:600;margin-bottom:4px} figure.chart svg{width:100%;height:auto;display:block}
.chart .lbl{font-size:13.5px;fill:var(--ink)} .chart .val{font-size:13px;fill:var(--ink2);paint-order:stroke;stroke:var(--surf);stroke-width:3px} .chart .grp{font-size:13.5px;font-weight:700;fill:var(--ink2)} .chart .gl{stroke:var(--grid);stroke-width:1} .chart .gt{font-size:11.5px;fill:var(--ink2)}
.chart .ci{stroke:var(--ink);stroke-width:1.5} .chart .ref{stroke:var(--ink2);stroke-width:1;stroke-dasharray:4 3} .chart .reft{font-size:12px;fill:var(--ink2)}
.chart .s1{fill:var(--s1)} .chart .s2{fill:var(--s2)} .chart .s3{fill:var(--s3)} .chart .s4{fill:var(--s4)} .chart .s5{fill:var(--s5)} .chart .gray{fill:var(--gray)}
.charts{display:flex;flex-wrap:wrap;gap:0 16px} .charts figure.chart{flex:1 1 520px}
.note{color:var(--ink2);font-size:13px;margin:.3em 0}
.controls{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:flex-end;background:var(--surf);border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:10px 0;position:sticky;top:44px;z-index:3}
.controls label{display:flex;flex-direction:column;font-size:12px;color:var(--ink2);gap:2px}
.controls select,.controls input,.controls button{font:inherit;font-size:13.5px;padding:3px 6px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink)}
.controls button{cursor:pointer} .count{font-size:13px;color:var(--ink2);margin-left:auto}
table.grid{width:100%;border-collapse:separate;border-spacing:0}
table.grid th{position:sticky;top:0;background:var(--infobg);text-align:left;padding:6px 8px;font-size:13px;border-bottom:1px solid var(--line)}
table.grid td{vertical-align:top;padding:10px 8px;border-bottom:1px solid var(--line)}
table.grid tr.row:nth-child(even) td{background:color-mix(in srgb,var(--line) 14%,transparent)}
tr.row[hidden]{display:none}
.c-photo{width:210px;min-width:190px} .c-cands{min-width:600px} .c-ans{min-width:230px} .c-old{min-width:250px} .c-verd{min-width:300px} .c-wrong{min-width:240px}
a.th{display:inline-block;line-height:0} a.th img{max-width:100%;border-radius:5px;border:1px solid var(--line);background:#8884}
a.th.big img{width:190px} .cand a.th img{width:104px;height:78px;object-fit:cover} .oldp a.th img{width:200px}
.missing{display:inline-block;padding:20px 10px;color:var(--ink2);border:1px dashed var(--line);border-radius:5px;font-size:12px}
.cands{display:flex;gap:4px;flex-wrap:nowrap}
figure.cand{margin:0;width:112px;flex:0 0 112px;padding:3px;border:2px solid transparent;border-radius:7px} figure.cand.right{border-color:var(--good);background:var(--goodbg)}
figure.cand figcaption{font-size:11.5px;line-height:1.3;margin-top:3px} .id{display:inline-block;max-width:104px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom}
.rt{color:var(--good);font-weight:700}
.tags{display:flex;flex-wrap:wrap;gap:2px;margin-top:2px}
.chip{display:inline-block;padding:0 6px;border-radius:5px;font-size:11px;font-weight:600;border:1px solid transparent}
.chip.ok{background:var(--goodbg);color:var(--good);border-color:var(--good)} .chip.bad{background:var(--badbg);color:var(--bad);border-color:var(--bad)} .chip.na{background:var(--infobg);color:var(--ink2)}
.pill{padding:0 7px;border-radius:99px;font-size:12px;background:var(--infobg)} .pill.e-same{background:var(--infobg)} .pill.e-worse{background:var(--warnbg);color:var(--warn)} .pill.e-repaired{background:var(--goodbg);color:var(--good)} .pill.e-decoy{background:var(--badbg);color:var(--bad)}
.small{font-size:12.5px;color:var(--ink2);margin:.2em 0} .meta{margin-top:5px;font-size:13px}
table.ans{font-size:12.5px} table.ans td{padding:2px 6px 2px 0;vertical-align:top;border:0}
.mrow{margin:3px 0;display:flex;gap:6px;align-items:center;flex-wrap:wrap} .mname{font-size:12px;color:var(--ink2);min-width:92px}
.text{max-height:170px;overflow:auto;white-space:pre-wrap;font-size:11.5px}
ol.reasons{margin:.3em 0;padding-left:1.3em;font-size:12.5px}
#lb{position:fixed;inset:0;background:rgba(0,0,0,.86);display:flex;flex-direction:column;align-items:center;justify-content:center;z-index:50;cursor:zoom-out}
#lb[hidden]{display:none} #lb img{max-width:94vw;max-height:88vh;border-radius:6px} #lb p{color:#eee;margin:8px;font-size:13px}
footer{max-width:1500px;margin:30px auto 20px;padding:0 16px;color:var(--ink2);font-size:12.5px}
@media (max-width:800px){.card{min-width:0} .c-cands{min-width:520px}}
"""

JS = """
(function(){
var lb=document.createElement('div');lb.id='lb';lb.hidden=true;document.body.appendChild(lb);
function closeLb(){lb.hidden=true;lb.innerHTML='';}
document.addEventListener('click',function(e){
  var a=e.target.closest&&e.target.closest('a.th');
  if(a){e.preventDefault();lb.innerHTML='<img alt=""><p></p>';lb.querySelector('img').src=a.getAttribute('href');lb.querySelector('p').textContent=a.getAttribute('data-cap')||'';lb.hidden=false;return;}
  if(!lb.hidden)closeLb();
});
document.addEventListener('keydown',function(e){if(e.key==='Escape')closeLb();});
document.querySelectorAll('.browser').forEach(function(b){
  var tbody=b.querySelector('tbody'),rows=[].slice.call(tbody.querySelectorAll('tr.row')),search=b.querySelector('input[type=search]'),
      cnt=b.querySelector('.count'),sortSel=b.querySelector('.sortby'),dirBtn=b.querySelector('.sortdir'),desc=false;
  rows.forEach(function(r){r._res=JSON.parse(r.getAttribute('data-res')||'{}');r._ans=JSON.parse(r.getAttribute('data-ans')||'{}');});
  var sels=[].slice.call(b.querySelectorAll('select[data-f]'));
  function apply(){
    var f={};sels.forEach(function(s){f[s.getAttribute('data-f')]=s.value;});
    var q=search.value.trim().toLowerCase(),n=0;
    rows.forEach(function(r){
      var ok=true;
      sels.forEach(function(s){var k=s.getAttribute('data-f');if(['opt','res','ans'].indexOf(k)<0&&f[k]&&r.getAttribute('data-'+k)!==f[k])ok=false;});
      if(q&&(r.getAttribute('data-q')||'').indexOf(q)<0)ok=false;
      var keys=f.opt?[f.opt]:Object.keys(r._res);
      if(f.res){
        var vals=keys.filter(function(k){return k in r._res;}).map(function(k){return r._res[k];});
        if(!vals.length)ok=false;
        else if(f.res==='right'&&!vals.every(function(v){return v===1;}))ok=false;
        else if(f.res==='wrong'&&!vals.every(function(v){return v===0;}))ok=false;
        else if(f.res==='mixed'&&(f.opt||vals.every(function(v){return v===vals[0];})))ok=false;
      }
      if(f.ans){var akeys=f.opt?[f.opt]:Object.keys(r._ans);if(!akeys.some(function(k){return r._ans[k]===f.ans;}))ok=false;}
      r.hidden=!ok;if(ok)n++;
    });
    cnt.textContent=n+' of '+rows.length+' photos';
  }
  function sort(){
    var key=sortSel.value,dir=desc?-1:1;
    rows.slice().sort(function(x,y){
      var a=x.getAttribute('data-s-'+key)||'',c=y.getAttribute('data-s-'+key)||'',na=parseFloat(a),nc=parseFloat(c);
      if(!isNaN(na)&&!isNaN(nc)&&String(na)===a&&String(nc)===c)return (na-nc)*dir;
      return a.localeCompare(c)*dir;
    }).forEach(function(r){tbody.appendChild(r);});
  }
  sels.forEach(function(s){s.addEventListener('change',apply);});
  search.addEventListener('input',apply);
  sortSel.addEventListener('change',sort);
  dirBtn.addEventListener('click',function(){desc=!desc;dirBtn.textContent=desc?'descending':'ascending';sort();});
  b.querySelector('.reset').addEventListener('click',function(){sels.forEach(function(s){s.value='';});search.value='';apply();});
  apply();
});
})();
"""


# ---------- the "How it works" page: a fixed explainer, no data ----------

FLOW = [  # (step title, two lines of what it does, the test that checks it (title, line))
    ("1. Read the old report (PDF)", "Pulls out every report photo and the text on its page", "(item name, condition). Meridian: 225 photos.",
     "Reader check", "checked by hand on all 11 PDFs"),
    ("2. Read the new photos", "Gets each photo's date and sets aside photos it can't use", "(older than the report, or unreadable).",
     "Not tested on its own", ""),
    ("3. Embedder: find look-alikes", "Turns every photo into a fingerprint (a list of numbers) and lists", "the 5 report photos most like each new photo, with a score.",
     "Test 1, Test 1b", "CLIP, DINOv2, MegaLoc (used), SigLIP 2"),
    ("4. Picker: choose one of the 5, or none", "MegaLoc's #1 ('first choice', used): no extra step, just keep #1", "if its score is over the cutoff. Or a 2nd check: LightGlue or a VLM.",
     "Test 1, 1b, 1c, 1d, 1e, 1f", "MegaLoc's #1, LightGlue, 3 VLMs"),
    ("5. Newest wins", "If two new photos match the same report photo,", "the newest one replaces it.",
     "Not tested on its own", ""),
    ("6. Verdict: did the item change?", "An AI model looks at the old photo, the new photo and the page", "text, and says same, worse, repaired, or can't tell.",
     "Test 2 (Luna)", "local models: Test 1d, Test 1e"),
    ("7. Report page", "Old and new side by side, with the verdict and flags. A person", "reviews it, fixes wrong matches and exports a CSV.",
     "Review round", "browser check, not a scored test"),
]


def flow_svg():
    h, gap = 72, 22
    parts = []
    for i, (title, l1, l2, ct, cl) in enumerate(FLOW):
        y = 8 + i * (h + gap)
        key = i in (2, 3, 5)  # the steps the tests compare options for
        parts.append(f'<rect x="8" y="{y}" width="480" height="{h}" rx="10" class="{"fk" if key else "fb"}"/>'
                     f'<text x="24" y="{y + 24}" class="ft">{esc(title)}</text>'
                     f'<text x="24" y="{y + 44}" class="fs">{esc(l1)}</text><text x="24" y="{y + 61}" class="fs">{esc(l2)}</text>'
                     f'<line x1="488" y1="{y + h / 2}" x2="528" y2="{y + h / 2}" class="fd"/>'
                     f'<rect x="528" y="{y + 8}" width="244" height="{h - 16}" rx="8" class="{"fc" if cl else "fn"}"/>'
                     f'<text x="542" y="{y + 31}" class="ft2">{esc(ct)}</text><text x="542" y="{y + 50}" class="fs2">{esc(cl)}</text>')
        if i < len(FLOW) - 1:
            parts.append(f'<line x1="248" y1="{y + h}" x2="248" y2="{y + h + gap - 3}" class="fa" marker-end="url(#ah)"/>')
    H = 8 + len(FLOW) * (h + gap)
    return (f'<svg viewBox="0 0 780 {H}" width="100%" style="max-width:780px" role="img" aria-label="Flow of the Re-Walk tool, with the test that checks each step">'
            '<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" class="fah"/></marker></defs>'
            + "".join(parts) + "</svg>")


HOWTO_CSS = """<style>
.fb{fill:var(--surf);stroke:var(--line);stroke-width:1.5} .fk{fill:var(--surf);stroke:var(--accent);stroke-width:2.5}
.fc{fill:var(--infobg);stroke:none} .fn{fill:none;stroke:var(--line);stroke-dasharray:4 3}
.ft{fill:var(--ink);font:600 15px system-ui,sans-serif} .fs{fill:var(--ink2);font:13px system-ui,sans-serif}
.ft2{fill:var(--ink);font:600 13px system-ui,sans-serif} .fs2{fill:var(--ink2);font:12px system-ui,sans-serif}
.fa{stroke:var(--ink2);stroke-width:1.5} .fah{fill:var(--ink2)} .fd{stroke:var(--line);stroke-width:1.5;stroke-dasharray:3 3}
.howto h2{margin-top:1.6em} .howto dt{font-weight:600;margin-top:.7em} .howto dd{margin:0 0 0 1.2em;color:var(--ink2);max-width:95ch}
</style>"""

HOWTO_TESTS = [  # (test, the question it asked, what it changed)
    ("Reader check", "Does the reader pull out the right photos from each PDF?", "Checked by hand on 11 PDFs."),
    ("Test 1", "Which embedder and which picker match best, on the Meridian report alone?", "First tests of steps 3 and 4. MegaLoc was best, but the test was too easy to separate the options."),
    ("Test 1b", "Same question, made harder: 701 photos from 8 other reports added as look-alike traps.", "Added SigLIP 2 and the local Qwen model. MegaLoc + first choice stays the free default; Luna picks best."),
    ("Test 1c", "Qwen answered the image number instead of the candidate number. Does a clearer prompt fix it?", "Only the prompt changed. It didn't fix it (3 of 20)."),
    ("Test 1d", "Label the candidates A to E instead. And how do Qwen and Gemma do on verdicts?", "Letters helped Gemma a bit; both local models were far behind on verdicts."),
    ("Test 1e", "Let the local models think before answering, and show them one solved example. Does that help?", "Thinking did not help: Gemma 54.6% on the 162 photos (first choice 89.8%); 10-photo verdict checks too small to trust."),
    ("Test 1f", "Is MegaLoc's cutoff too high because the 'no match' examples found their own report? Match them without it, then check on 40 new ones.",
     "Cutoff with the distractors falls from 0.2801 to 0.2011 (first choice 104/108, Test 1b 97/108); it beats the app's 0.1889 by 2 of 202."),
    ("Test 2", "Step 6: how often is the verdict (same / worse / repaired) right? The whole tool runs 3 times on 9 photo sets.", "Luna: 79.4% right. Always saying 'same' would get 33.8%."),
    ("Test 2 local", "The same verdict test with Qwen and Gemma on this PC.", "Both at or below always saying 'same' (thinking off)."),
]


def howto_page():
    rows = "".join(f"<tr><td><b>{esc(t)}</b></td><td>{esc(q)}</td><td>{esc(a)}</td></tr>" for t, q, a in HOWTO_TESTS)
    return HOWTO_CSS + f"""<div class="howto">
<h1>How it works</h1>
<p class="lead">Re-Walk takes an old building condition report (a PDF with photos) and a folder of new photos from a new walk-through.
It finds which new photo shows the same item as each report photo, swaps in the newest one, and says whether the item got worse, stayed the same, or was repaired.
The tests check each step of that flow, one at a time, on photos where the right answer is known.</p>

<h2>The flow</h2>
<p>Each box on the left is a step in the tool. Blue-outlined steps have several options to choose from, and the tests compare them. The box on the right says which test checks that step.</p>
{flow_svg()}

<h2>The words</h2>
<dl>
<dt>Report photo / new photo</dt><dd>A report photo is a photo in the old PDF. A new photo is one from the new walk-through.</dd>
<dt>Embedder</dt><dd>A vision model that turns a photo into a fingerprint: a list of numbers. Photos that look alike get similar numbers, so the tool can compare one new photo with all 225 report photos in a fraction of a second.
Options tried: CLIP, DINOv2, SigLIP 2 (general image models) and MegaLoc (made for recognising places; the one used).</dd>
<dt>Score</dt><dd>How alike two fingerprints are, from 0 to 1. Higher means more alike.</dd>
<dt>Top 5 (candidates)</dt><dd>The 5 report photos with the highest score for one new photo. The right one is almost always among them; the question is which one.</dd>
<dt>Picker</dt><dd>Decides which of the top 5 is really the same item, or that none is. Options:
<b>first choice</b> = just trust MegaLoc: keep its #1 if the score is over the cutoff. There is no extra model; "MegaLoc + first choice" means MegaLoc alone. Free and instant; used now.
The other pickers add a second check on MegaLoc's top 5:
<b>LightGlue</b> (counts matching points between the two photos),
or a <b>VLM</b> (an AI model that looks at the photos and answers): Luna on Azure (paid), or Qwen 4B and Gemma 12B on this PC (free, slower).</dd>
<dt>Cutoff</dt><dd>The lowest score that still counts as a match. Below it the photo gets "no match". It is set on the calibration photos (set_1), not on the photos that are scored.</dd>
<dt>VLM</dt><dd>Vision-language model: an AI model that reads images and text and answers in text. Used as a picker (step 4) and for the verdict (step 6).</dd>
<dt>Verdict</dt><dd>The VLM's answer for one replaced photo: same, worse, repaired, or can't tell, plus whether it is the same item and a one-line reason.</dd>
</dl>

<h2>What a test is</h2>
<p>There is no real new walk-through with known answers, so the test photos are <b>AI-edited copies of the Meridian report photos</b>. For each copy we know which report photo it belongs to and whether the item was made worse, repaired, or left the same.
A test runs one step (or the whole tool) on these photos and counts how often it gets the known answer.</p>
<dl>
<dt>Levels</dt><dd><b>aligned</b>: same framing, only the item changed. <b>mild</b>: the camera moved a little. <b>hard</b>: moved more, different light. Harder levels are closer to a real walk-through.</dd>
<dt>Sets</dt><dd>Each level has 3 sets: set_1 tunes things like the cutoff, and set_2 and set_3 are scored. That way nothing is tuned on the photos it is scored on.</dd>
<dt>Decoys and negatives</dt><dd>Photos of things that are not in the report. The right answer for them is "no match".</dd>
<dt>Rules first</dt><dd>Each test's rules (photos, options, what counts as right, what passes) are written into plan.md and committed <b>before</b> it runs, and never changed afterwards. That keeps the results honest.</dd>
<dt>95% range</dt><dd>How much a number could move with a different set of photos (a bootstrap over the 26 report items). Two options whose ranges overlap a lot are not clearly different.</dd>
</dl>

<h2>The tests, in order</h2>
<table class="data"><thead><tr><th>Test</th><th>The question</th><th>What it found</th></tr></thead><tbody>{rows}</tbody></table>
<p>Each test has its own page in the menu, with the rules, the numbers and every photo it used.</p>
</div>"""


def page(fname, title, body, pages, desc=""):
    nav = "".join(f'<a class="nav{" on" if f == fname else ""}" href="{f}">{esc(lab)}</a>' for f, lab in pages)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="color-scheme" content="light dark"><title>{esc(title)} · Re-Walk tests</title><style>{CSS}</style></head><body>'
            f'<header class="top"><nav><span class="brand">Re-Walk tests</span>{nav}</nav></header><main>{body}</main>'
            f'<footer>Local, offline, private. The photos are AI-edited copies of report photos and real report photos: do not share this folder. '
            f'{esc(LAST_BUILD.get("note", ""))}</footer><script>{JS}</script></body></html>')


def head_block(t, plan_state=""):
    compared = "".join(f'<span class="opt">{esc(c)}</span>' for c in t["compared"])
    return (f'<h1>{esc(t["name"])}</h1><p class="meta-line">{esc(t["date"])} · {badge(t["state"], t["result"]) if t.get("result") else ""}</p>'
            f'<p class="lead">{esc(t["purpose"])}</p><div class="chips">{compared}</div>')


# ---------- page assembly helpers ----------

def panel(pid, title, inner, open_=True):
    return f'<details class="panel" id="{pid}"{" open" if open_ else ""}><summary>{esc(title)}</summary><div class="prose">{inner}</div></details>'


def test_page(ctx, t, plan, *, top="", charts="", browsers="", summary="", extra_rules=None, done_extra=None, tables_html=None):
    """Assemble one test's page in the order: purpose and rules, result tables, key numbers, per-photo browser, notes."""
    rules = extra_rules or (section(plan, t["rules"]) if t.get("rules") else "")
    done = done_extra if done_extra is not None else (section(plan, t["done"]) if t.get("done") else "")
    links = ([("rules", "rules")] if rules else []) + ([("tables", "result tables")] if (summary or tables_html) else []) + [("charts", "key numbers")] \
        + ([("photos", "per-photo browser")] if browsers else []) + ([("notes", "notes")] if done else [])
    jump = '<p class="note">Jump to: ' + " · ".join(f'<a href="#{a}">{b}</a>' for a, b in links) + "</p>"
    body = head_block(t) + top + jump
    body += panel("rules", "Rules (fixed before running; from plan.md)", md(rules, 3)) if rules else ""
    body += panel("tables", "Result tables (from the results folder's summary.md)", tables_html or md(re.sub(r"^# .*\n", "", summary, count=1), 2)) if (summary or tables_html) else ""
    body += '<h2 id="charts">Key numbers and charts</h2>' + (f'<div class="charts">{charts}</div>' if charts else '<p class="note">No charts for this test.</p>')
    if browsers:
        body += '<h2 id="photos">Per-photo browser</h2>' + browsers
    body += panel("notes", "Notes from plan.md (what was found, checks, caveats)", md(done, 3), False) if done else ""
    ctx.pages.append((t["file"], t["name"], body))
    ctx.cards.append(t)


def new_row(key, cands, scores, accept, answers, strips, resolve, level, photo, edit, item):
    return {"key": key, "level": level, "set": photo.split("/")[0], "photo": photo, "edit": edit, "item": item, "new_path": new_photo_path(level, photo),
            "cands": cands, "scores": scores, "accept": accept, "answers": answers, "strips": strips, "resolve": resolve}


def real_rows(rows):
    return [r for r in rows if r["expected_verdict"] != "decoy"]


def pick_of(v):
    return None if v in ("none", "not run", "", None) else v


def rank_bars(counts, cls, order=("1", "2", "3", "4", "5", "none", "other")):
    return [{"label": f"rank {k}" if k.isdigit() else k, "value": counts[k], "text": str(counts[k]), "cls": cls} for k in order if counts[k] or k in ("1", "none")]


# ---------- Test 1 ----------

def build_t1(ctx, plan, T1):
    d = ROOT / "results" / "test1"
    rows = read_csv(d / "per_photo.csv")
    if not rows:
        return
    summary = read_text(d / "summary.md")
    cut, gal = parse_cutoffs(summary), Gallery("t1")
    qk = lambda r: key_of(r["level"], r["photo"])  # noqa: E731
    E = ["clip", "dinov2", "megaloc"]
    emb = {e: emb_or_none(ROOT / "runs" / "test1_cache" / f"emb_{e}.npz", rows, qk, f"{e}_top5", f"{e}_score") for e in E}
    sc = lambda e, key, ids: [emb[e].sim(key, c) if emb[e] else None for c in ids]  # noqa: E731
    prow = []
    for r in rows:
        key, cands = qk(r), r["megaloc_top5"].split(";")
        ans = []
        for e, lab, sh in (("clip", "CLIP top-1", "CLIP"), ("dinov2", "DINOv2 top-1", "DINO")):
            s = float(r[f"{e}_score"])
            pick = r[f"{e}_top1"] if s >= cut.get(e, -9) else None
            ans.append(answer_row(e, lab, sh, pick, T(r[f"{e}_right_with_cutoff"]), f"{r[f'{e}_top1']} ({s:.3f})" + ("" if pick else ", under the cutoff: no match"), "1" if pick else "none"))
        for opt, lab, sh, col, rc in (("first", "First choice (MegaLoc)", "1st", "first_pick", "first_right"), ("lightglue", "LightGlue", "LG", "lightglue_pick", "lightglue_right"),
                                      ("vlm", "VLM (Luna)", "VLM", "vlm_pick", "vlm_right")):
            pick = pick_of(r[col])
            extra = f" ({r['lightglue_count']} points)" if opt == "lightglue" else ""
            ans.append(answer_row(opt, lab, sh, pick, T(r[rc]), pick_text(pick, cands) + extra, rank_token(pick, cands)))
        strips = [(f"{lab} top 5", r[f"{e}_top5"].split(";"), sc(e, key, r[f"{e}_top5"].split(";"))) for e, lab in (("clip", "CLIP"), ("dinov2", "DINOv2"))]
        prow.append(new_row(key, cands, sc("megaloc", key, cands), set(filter(None, r["acceptable_ids"].split(";"))), ans, strips, gal.path,
                            r["level"], r["photo"], r["expected_verdict"], r["item_id"]))
    opts = [("clip", "CLIP top-1"), ("dinov2", "DINOv2 top-1"), ("first", "First choice (MegaLoc)"), ("lightglue", "LightGlue"), ("vlm", "VLM (Luna)")]
    m, real = mh(rows), real_rows(mh(rows))
    n_first, n_lg, n_vlm = count(m, "first_right"), count(m, "lightglue_right"), count(m, "vlm_right")
    a_first, a_vlm = n_first / len(m), n_vlm / len(m)
    passes = a_first >= 0.90 and a_first >= a_vlm - 0.05
    T1.update(headline=[f"First choice (MegaLoc) {pct(n_first, len(m))} on mild+hard", f"VLM (Luna) {pct(n_vlm, len(m))}, LightGlue {pct(n_lg, len(m))}",
                        f"Best embedder: MegaLoc, top-5 {pct(count(real, 'megaloc_top5_ok'), len(real))}"],
              state="ok" if passes else "warn", result="Passed: the first choice wins, no VLM needed" if passes else "The first choice failed the rule")
    ch = bars("Right picks on scored mild+hard (108 photos), decoys included", [
        {"label": "First choice (MegaLoc)", "value": 100 * a_first, "text": pct(n_first, len(m)), "cls": "s1"},
        {"label": "LightGlue", "value": 100 * n_lg / len(m), "text": pct(n_lg, len(m)), "cls": "s2"},
        {"label": "VLM (Luna)", "value": 100 * a_vlm, "text": pct(n_vlm, len(m)), "cls": "s3"}], refs=[(90, "90% needed"), (100 * (a_vlm - 0.05), "VLM minus 5")],
        note="The rule: a free option needs at least 90% and no more than 5 points behind the VLM. Test 1 has no intervals.")
    er = []
    for lv in LEVELS:
        sel = real_rows([r for r in rows if r["level"] == lv])
        if not sel:
            continue
        er.append({"group": f"{lv} (real photos)"})
        er += [{"label": f"{e} top-1", "value": 100 * count(sel, f"{e}_top1_ok") / len(sel), "text": pct(count(sel, f"{e}_top1_ok"), len(sel)), "cls": c} for e, c in zip(E, ("s2", "s3", "s1"))]
    ch += bars("Top-1 by embedder and level (before any cutoff)", er)
    v = Counter(o["token"] for r in prow for o in r["answers"] if o["opt"] == "vlm")
    ch += bars("Which candidate rank the VLM picked (162 photos)", rank_bars(v, "s3"), vmax=max(v.values()), unit="",
               note="MegaLoc's top 1 is the right photo for every real photo, so rank 1 is usually right.")
    top = tiles([(p1(a_first), "first choice (MegaLoc), scored mild+hard"), (p1(a_vlm), "VLM (Luna), same photos"), (p1(n_lg / len(m)), "LightGlue, same photos"),
                 ("162", "scored photos (26 scenes)")])
    test_page(ctx, T1, plan, top=top, charts=ch, summary=summary, browsers=picker_browser(prow, opts))
    for e in E:
        ctx.embedders.append(["Test 1", e, "Meridian, 453 photos (old reader)", pct(count(real, f"{e}_top1_ok"), len(real)), pct(count(real, f"{e}_top5_ok"), len(real)),
                              pct(count(m, f"{e}_right_with_cutoff"), len(m)), str(cut.get(e, "-")), "-", "not recorded", "-"])
    u = usage_stats(list(read_json(ROOT / "runs" / "test1_cache" / "vlm.json").values()))
    for lab, col, us, note in (("First choice (MegaLoc)", "first_right", None, "free, local"), ("LightGlue (DISK)", "lightglue_right", None, "free, local"),
                               ("VLM: Luna (gpt-5.6-luna)", "vlm_right", u, "paid; dollars not recorded for this version")):
        ctx.pickers.append(["Test 1", lab, "108", pct(count(m, col), len(m)), "-", pct(count(rows, col), len(rows)),
                            f"{us['sec']:.1f}" if us else "-", f"{us['in']:.0f} / {us['out']:.0f}" if us else "-", "-", note])


# ---------- Test 1b ----------

IV_KEY = {"first": "first choice", "lightglue": "LightGlue", "luna": "Luna (gpt-6-luna)", "qwen": "Qwen3.5 4B"}


def build_t1b(ctx, plan, T1B):
    d = ROOT / "results" / "test1b"
    rows = read_csv(d / "per_photo.csv")
    if not rows:
        return
    summary, gal = read_text(d / "summary.md"), Gallery("t1b")
    ct = find_table(summary, header_has="Meridian + distractors")
    cut = {r[0]: float(r[2]) for r in ct["rows"]} if ct else {}
    qk = lambda r: key_of(r["level"], r["photo"])  # noqa: E731
    E = ["clip", "dinov2", "megaloc", "siglip2"]
    emb = {e: emb_or_none(ROOT / "runs" / "test1b_cache" / f"emb_{e}.npz", rows, qk, f"dist_{e}_top5", f"dist_{e}_score") for e in E}
    sc = lambda e, key, ids: [emb[e].sim(key, c) if emb[e] else None for c in ids]  # noqa: E731
    caches = {k: read_json(ROOT / "runs" / "test1b_cache" / f"vlm_{k}.json") for k in ("luna", "qwen")}
    prow = []
    for r in rows:
        key, cands = qk(r), r["dist_megaloc_top5"].split(";")
        ans = []
        for e, lab, sh in (("clip", "CLIP top-1", "CLIP"), ("dinov2", "DINOv2 top-1", "DINO"), ("siglip2", "SigLIP 2 top-1", "SigLIP")):
            s = float(r[f"dist_{e}_score"])
            pick = r[f"dist_{e}_top1"] if s >= cut.get(e, -9) else None
            ans.append(answer_row(e, lab, sh, pick, T(r[f"dist_{e}_right_with_cutoff"]), f"{r[f'dist_{e}_top1']} ({s:.3f})" + ("" if pick else ", under the cutoff: no match"), "1" if pick else "none"))
        for opt, lab, sh, col, rc in (("first", "First choice (MegaLoc)", "1st", "first_pick", "first_right"), ("lightglue", "LightGlue", "LG", "lightglue_pick", "lightglue_right"),
                                      ("luna", "Luna (gpt-6-luna)", "Luna", "luna_pick", "luna_right"), ("qwen", "Qwen3.5 4B", "Qwen", "qwen_pick", "qwen_right")):
            pick = pick_of(r[col])
            extra = f" ({r['lightglue_count']} points)" if opt == "lightglue" else ""
            rec = caches.get(opt, {}).get(f"{key}|{','.join(cands)}")
            if rec:
                extra = f" (answered {rec['choice']})"
            ans.append(answer_row(opt, lab, sh, pick, T(r[rc]) if r[rc] in ("True", "False") else None, pick_text(pick, cands) + extra, rank_token(pick, cands)))
        strips = [(f"{lab} top 5 (with the distractors)", r[f"dist_{e}_top5"].split(";"), sc(e, key, r[f"dist_{e}_top5"].split(";"))) for e, lab in (("clip", "CLIP"), ("dinov2", "DINOv2"), ("siglip2", "SigLIP 2"))]
        prow.append(new_row(key, cands, sc("megaloc", key, cands), set(filter(None, r["acceptable_ids"].split(";"))), ans, strips, gal.path,
                            r["level"], r["photo"], r["expected_verdict"], r["item_id"]))
    opts = [("clip", "CLIP top-1"), ("dinov2", "DINOv2 top-1"), ("siglip2", "SigLIP 2 top-1"), ("first", "First choice (MegaLoc)"), ("lightglue", "LightGlue"), ("luna", "Luna (gpt-6-luna)"), ("qwen", "Qwen3.5 4B")]
    m = mh(rows)
    real = real_rows(m)
    n = {p: count(m, f"{p}_right") for p in IV_KEY}
    pt = find_table(summary, header_has="interval")
    iv = {r[0]: interval(r[2]) for r in pt["rows"]} if pt else {}
    a_luna = n["luna"] / len(m)
    gap = (0.90 - n["first"] / len(m)) * 100
    T1B.update(headline=[f"Luna {pct(n['luna'], len(m))} on mild+hard, first choice {pct(n['first'], len(m))}", f"LightGlue {pct(n['lightglue'], len(m))}, Qwen3.5 4B {pct(n['qwen'], len(m))} (it answered the image number)",
                         f"MegaLoc is still the best embedder (top-5 {pct(count(real, 'dist_megaloc_top5_ok'), len(real))})"],
              state="warn", result=f"The first choice missed 90% by {gap:.1f} points, so Luna wins")
    pr = [{"label": lab, "value": 100 * n[k] / len(m), "lo": iv.get(IV_KEY[k], (None, None))[0], "hi": iv.get(IV_KEY[k], (None, None))[1], "text": pct(n[k], len(m)), "cls": c}
          for lab, k, c in (("First choice (MegaLoc)", "first", "s1"), ("LightGlue", "lightglue", "s2"), ("Luna (gpt-6-luna)", "luna", "s3"), ("Qwen3.5 4B", "qwen", "s4"))]
    ch = bars("Right picks on scored mild+hard, distractor gallery (95% interval over scenes)", pr, refs=[(90, "90% needed"), (100 * (a_luna - 0.05), "Luna minus 5")],
              note="The intervals are wide because the 156 real photos are only 26 scenes.")
    et = find_table(summary, title_has="Meridian + distractors, scored mild+hard, 95% intervals")
    eiv = {r[0]: (interval(r[1]), interval(r[2])) for r in et["rows"]} if et else {}
    er = []
    for e, c in zip(E, ("s2", "s3", "s1", "s4")):
        (l1, h1), (l5, h5) = eiv.get(e, ((None, None), (None, None)))
        er += [{"label": f"{e} top-1", "value": 100 * count(real, f"dist_{e}_top1_ok") / len(real), "lo": l1, "hi": h1, "text": pct(count(real, f"dist_{e}_top1_ok"), len(real)), "cls": c},
               {"label": f"{e} top-5", "value": 100 * count(real, f"dist_{e}_top5_ok") / len(real), "lo": l5, "hi": h5, "text": pct(count(real, f"dist_{e}_top5_ok"), len(real)), "cls": c}]
    ch += bars("Embedders on mild+hard real photos, with the distractors", er)
    au = find_table(summary, title_has="No-match AUROC")
    if au:
        ch += bars("No-match AUROC on the scored photos (1.0 = a cutoff separates them perfectly)",
                   [{"label": f"{r[0]}, {'+ distractors' if 'distr' in r[1] else 'Meridian only'}", "value": float(r[3]), "text": r[3], "cls": "s1" if "distr" in r[1] else "s2"} for r in au["rows"]], vmax=1.0, unit="")
    lc, qc = (Counter(str(v["choice"]) for v in caches[k].values()) for k in ("luna", "qwen"))
    ch += bars("The number each VLM answered (162 photos)", [{"group": "Luna"}] + [{"label": f"answered {k}", "value": lc[k], "text": str(lc[k]), "cls": "s3"} for k in "012345"]
               + [{"group": "Qwen3.5 4B (it never answered 1)"}] + [{"label": f"answered {k}", "value": qc[k], "text": str(qc[k]), "cls": "s4"} for k in "012345"],
               vmax=max([*lc.values(), *qc.values()]), unit="", note="The right candidate is number 1 for every real photo. Qwen mostly answered the image number instead of the candidate number.")
    top = tiles([(p1(a_luna), "Luna, scored mild+hard"), (p1(n["first"] / len(m)), "first choice (MegaLoc), cutoff 0.2801"), (p1(n["lightglue"] / len(m)), "LightGlue"),
                 (p1(n["qwen"] / len(m)), "Qwen3.5 4B, old prompt"), ("926", "photos in the gallery (225 + 701 distractors)")])
    test_page(ctx, T1B, plan, top=top, charts=ch, summary=summary, browsers=picker_browser(prow, opts))
    timing = read_json(ROOT / "runs" / "test1b_cache" / "timing.json")
    auroc = {(r[0], r[1]): r[3] for r in au["rows"]} if au else {}
    for gname, g, gl, ci in (("Meridian, 225 photos", "meridian", "Meridian", 1), ("Meridian + 701 distractors", "dist", "Meridian + distractors", 2)):
        for e in E:
            tm = timing.get("embed", {}).get(e)
            ctx.embedders.append(["Test 1b", e, gname, pct(count(real, f"{g}_{e}_top1_ok"), len(real)), pct(count(real, f"{g}_{e}_top5_ok"), len(real)),
                                  pct(count(m, f"{g}_{e}_right_with_cutoff"), len(m)), {r[0]: r[ci] for r in ct["rows"]}.get(e, "-") if ct else "-", auroc.get((e, gl), "-"),
                                  f"{tm['query_s'] / tm['n_query']:.2f} s per query photo; gallery {tm['gallery_s']:.0f} s" if tm else "-", str(tm["peak_mb"]) if tm else "-"])
    lg = timing.get("lightglue")
    for lab, k in (("First choice (MegaLoc)", "first"), ("LightGlue (DISK)", "lightglue"), ("Luna (gpt-6-luna)", "luna"), ("Qwen3.5 4B (Ollama, old prompt)", "qwen")):
        lo, hi = iv.get(IV_KEY[k], (None, None))
        us = usage_stats(list(caches[k].values())) if k in caches else None
        cost = f"${dollars(us['tot_in'], us['tot_out']) / us['calls']:.5f}" if us and k == "luna" else "$0" if k in ("qwen", "first", "lightglue") else "-"
        sec = f"{us['sec']:.1f}" if us else f"{lg['seconds'] / (lg['pairs'] / lg['per_photo']):.2f}" if k == "lightglue" and lg else "0.02 (embedding)" if k == "first" else "-"
        ctx.pickers.append(["Test 1b", lab, "108", pct(n[k], len(m)), f"{lo} to {hi}" if lo is not None else "-", pct(count(rows, f"{k}_right"), len(rows)), sec,
                            f"{us['in']:.0f} / {us['out']:.0f}" if us else "-", cost, "distractor gallery"])


# ---------- Test 1c ----------

def build_t1c(ctx, plan, T1C):
    d = ROOT / "results" / "test1c"
    summary = read_text(d / "summary.md")
    cache = read_json(ROOT / "runs" / "test1c_cache" / "qwen3.5-4b" / "vlm.json")
    if not summary and not cache:
        return
    b = {key_of(r["level"], r["photo"]): r for r in read_csv(ROOT / "results" / "test1b" / "per_photo.csv")}
    gal, emb = Gallery("t1b"), Emb(ROOT / "runs" / "test1b_cache" / "emb_megaloc.npz")
    prow, right = [], 0
    for k, v in cache.items():
        qkey, ids = k.split("|", 1)
        r, cands = b.get(qkey), ids.split(",")
        if not r:
            continue
        pick = cands[v["choice"] - 1] if v["choice"] else None
        accept = set(filter(None, r["acceptable_ids"].split(";")))
        right += pick in accept
        fp = pick_of(r["first_pick"])
        ans = [answer_row("qwen", "Qwen3.5 4B, clearer number prompt", "Qwen", pick, pick in accept, pick_text(pick, cands) + f" (answered {v['choice']})", rank_token(pick, cands)),
               answer_row("first", "First choice (Test 1b)", "1st", fp, T(r["first_right"]), pick_text(fp, cands), rank_token(fp, cands))]
        prow.append(new_row(qkey, cands, [emb.sim(qkey, c) for c in cands], accept, ans, [], gal.path, r["level"], r["photo"], r["expected_verdict"], r["item_id"]))
    n = len(prow)
    c = Counter(o["token"] for r in prow for o in r["answers"] if o["opt"] == "qwen")
    T1C.update(headline=[f"Qwen3.5 4B: {right} of {n} right (the rule needs 10)", "It still answers the image number (mostly 2)", "Free: 20 local calls, about 3 s each"],
               state="bad" if right < 10 else "ok", result=f"Failed: {right} of {n} right, the rule needs 10, so the run stopped")
    ch = bars("Qwen3.5 4B with the clearer number prompt: right of 20", [{"label": "Qwen3.5 4B", "value": right, "text": f"{right} of {n}", "cls": "s4"}], vmax=20, unit="", refs=[(10, "10 needed")])
    ch += bars("Which candidate rank Qwen picked", rank_bars(c, "s4"), vmax=max(c.values() or [1]), unit="", note="Rank 1 is right for every photo here. Qwen mostly said 2, the image number.")
    top = tiles([(f"{right} of {n}", "right (the rule needs 10)"), ("Qwen3.5 4B", "the only model run; there was no step 2")])
    test_page(ctx, T1C, plan, top=top, charts=ch, summary=summary, browsers=picker_browser(prow, [("qwen", "Qwen3.5 4B, numbers"), ("first", "First choice (Test 1b)")]))
    us = usage_stats(list(cache.values()))
    ctx.pickers.append(["Test 1c", "Qwen3.5 4B, clearer number prompt (Ollama)", "20", pct(right, n), "-", "not run", f"{us['sec']:.1f}" if us else "-",
                        f"{us['in']:.0f} / {us['out']:.0f}" if us else "-", "$0", "20-photo check only; thinking off"])


# ---------- Test 1d ----------

MODEL_NAME = {"qwen3.5-4b": "Qwen3.5 4B", "gemma4-12b-it-qat": "Gemma 4 12B", "luna": "Luna (gpt-6-luna)"}
MODEL_COLOR = {"qwen3.5-4b": "s4", "gemma4-12b-it-qat": "s5", "luna": "s3"}


def first_luna_answers(b, key, cands):
    """The first choice and Luna from Test 1b's per_photo row, as answer rows."""
    out = []
    for opt, lab, sh, col, rc in (("first", "First choice (Test 1b)", "1st", "first_pick", "first_right"), ("luna", "Luna (Test 1b, old prompt)", "Luna", "luna_pick", "luna_right")):
        if b:
            p = pick_of(b[col])
            out.append(answer_row(opt, lab, sh, p, T(b[rc]) if b[rc] in ("True", "False") else None, pick_text(p, cands), rank_token(p, cands)))
    return out


def build_t1d(ctx, plan, T1D):
    d = ROOT / "results" / "test1d"
    rows = read_csv(d / "per_photo.csv")
    if not rows:
        return
    summary, gal = read_text(d / "summary.md"), Gallery("t1b")
    b = {key_of(r["level"], r["photo"]): r for r in read_csv(ROOT / "results" / "test1b" / "per_photo.csv")}
    emb = Emb(ROOT / "runs" / "test1b_cache" / "emb_megaloc.npz")
    pairs = [(m.group(1), m.group(2)) for h in rows[0] if (m := re.match(r"(.+)_(letters|numbers)_choice$", h))]
    name = lambda s: MODEL_NAME.get(s, s)  # noqa: E731
    prow = []
    for r in rows:
        key, cands = key_of(r["level"], r["photo"]), r["candidates"].split(";")
        br = b.get(key)
        ans = first_luna_answers(br, key, cands)
        for slug_, prompt in pairs:
            if r[f"{slug_}_{prompt}_choice"] == "":
                continue
            ch, pick = int(r[f"{slug_}_{prompt}_choice"]), pick_of(r[f"{slug_}_{prompt}_pick"])
            lt = prompt == "letters"
            ans.append(answer_row(f"{slug_}_{prompt}", f"{name(slug_)}, {prompt}", f"{name(slug_).split()[0]} {'let' if lt else 'num'}", pick, T(r[f"{slug_}_{prompt}_right"]),
                                  pick_text(pick, cands, letters=lt) + ("" if lt else f" (answered {ch})"), rank_token(pick, cands, lt)))
        accept = set(filter(None, (br or {}).get("acceptable_ids", "").split(";")))
        prow.append(new_row(key, cands, [emb.sim(key, c) for c in cands], accept, ans, [], gal.path, r["level"], r["photo"], r["expected_verdict"], r["item_id"]))
    opts = [("first", "First choice (Test 1b)"), ("luna", "Luna (Test 1b, old prompt)")] + [(f"{s}_{p}", f"{name(s)}, {p}") for s, p in pairs]
    s1 = find_table(summary, header_has="right of 20")
    s2 = find_table(summary, header_has="95% interval (%)")
    heads = [f"{r[0]}, {r[1].split(' (')[0]}: {r[2]} ({'passes' if r[3] == 'yes' else 'fails'})" for r in (s1["rows"] if s1 else [])]
    g162 = next((count(mh(rows), f"{s}_{p}_right") for s, p in pairs if sum(r[f"{s}_{p}_choice"] != "" for r in rows) == len(rows)), None)
    T1D.update(headline=heads[:4] + ["Neither local model is usable as a picker or a verdict model"], state="bad",
               result="Qwen failed the 20-photo check" + (f"; Gemma passed it but picked {pct(g162, len(mh(rows)))} of the real task" if g162 is not None else ""))
    ch = ""
    if s1:
        ch += bars("Step 1: right of 20 photos (a prompt passes at 10)", [{"label": f"{name(r[0].replace(':', '-'))}, {r[1].split(' (')[0]}", "value": int(r[2].split("/")[0]), "text": f"{r[2]}  ({'passes' if r[3] == 'yes' else 'fails'})",
                                                                          "cls": "s4" if "qwen" in r[0] else "s5"} for r in s1["rows"]], vmax=20, unit="", refs=[(10, "10 needed")])
    if s2:
        def pc(s):
            return float(re.search(r"\(([\d.]+)%\)", s).group(1))
        ch += bars("Step 2: right picks on scored mild+hard (108 photos), 95% interval", [
            {"label": r[0].split(" (")[0].replace("gemma4:12b-it-qat", "Gemma 4 12B"), "value": pc(r[1]), "text": r[1], "lo": interval(r[2])[0], "hi": interval(r[2])[1],
             "cls": "s5" if "gemma" in r[0] else "s4" if "Qwen" in r[0] else "s3" if "Luna" in r[0] else "s1"} for r in s2["rows"]], note="Luna had the old number prompt and was not re-run, so it is not directly comparable.")
    gm = [(s, p) for s, p in pairs if sum(r[f"{s}_{p}_choice"] != "" for r in rows) == len(rows)]
    for s, p in gm:
        c = Counter(rank_token(pick_of(r[f"{s}_{p}_pick"]), r["candidates"].split(";"), p == "letters") for r in rows)
        order = list("ABCDE") + ["none"] if p == "letters" else ["1", "2", "3", "4", "5", "none"]
        ch += bars(f"{name(s)}, {p}: answers over {len(rows)} photos", [{"label": k, "value": c[k], "text": str(c[k]), "cls": MODEL_COLOR.get(s, "s5")} for k in order], vmax=max(c.values()), unit="",
                   note="The right candidate is A (rank 1) for every real photo, so a model that always says A would score well.")
    mrows = mh(rows)
    tl = []
    for s, p in gm:
        n, mhr = count(mrows, f"{s}_{p}_right"), mrows
        tl.append((p1(n / len(mhr)), f"{name(s)}, {p}, scored mild+hard ({n}/{len(mhr)})"))
        us = usage_stats(list(read_json(ROOT / "runs" / "test1d_cache" / s / p / "vlm.json").values()))
        lo = find_table(summary, header_has="95% interval (%)")
        ivs = {r[0]: r[2] for r in lo["rows"]} if lo else {}
        ivt = next((v for k, v in ivs.items() if k.replace(":", "-").startswith(s) and k.endswith(p)), "-")
        ctx.pickers.append(["Test 1d", f"{name(s)}, {p} prompt (Ollama)", "108", pct(n, len(mhr)), ivt, pct(count(rows, f"{s}_{p}_right"), len(rows)), f"{us['sec']:.1f}" if us else "-",
                            f"{us['in']:.0f} / {us['out']:.0f}" if us else "-", "$0", "thinking off; local"])
    for r in (s1["rows"] if s1 else []):
        ctx.pickers.append(["Test 1d", f"{name(r[0].replace(':', '-'))}, {r[1].split(' (')[0]} (Ollama)", "20 (check)", r[2], "-", "not run", "-", "-", "$0", f"20-photo check; passes: {r[3]}"])
    top = tiles([(r[2].replace("/", " of "), f"{r[0]}, {r[1].split(' (')[0]}: 20-photo check, passes: {r[3]}") for r in (s1["rows"] if s1 else [])] + tl)
    test_page(ctx, T1D, plan, top=top, charts=ch, summary=summary, browsers=picker_browser(prow, opts, letters=True, answers=list("ABCDE") + ["1", "2", "3", "4", "5", "none"]))


# ---------- the verdict per-photo browser (Test 2 and Test 1e) ----------

def photo_cell(r):
    ak = answer_keys().get(r["key"], {})
    old = ROOT / ak["report_photo"] if ak.get("report_photo") and ak["report_photo"] != "none" else None
    about = ""
    if ak.get("prompt") or old:
        about = ('<details class="about"><summary>about this photo</summary>'
                 + (f'<p class="small">Answer-key report photo:<br>{IMGS.th(old, cap="answer key: " + rel(old))}</p>' if old else "")
                 + (f'<p class="small"><b>Edit asked of the AI:</b> {esc(ak["prompt"])}</p>' if ak.get("prompt") else "")
                 + (f'<p class="small">Made from <span class="mono">{esc(ak["base_photo"])}</span></p>' if ak.get("base_photo") else "") + "</details>")
    return (f'<td class="c-photo">{IMGS.th(r["new_path"], cap=r["key"], cls="big")}<div class="meta"><b>{r["level"]}</b> · {r["set"]} · '
            f'<span class="pill e-{r["edit"]}">{r["edit"]}</span></div><div class="mono small">{esc(r["photo"].split("/")[-1])}</div>'
            f'<div class="small">{esc(r["item"] or "decoy: no right answer, should be no match")}</div>{about}</td>')


def verdict_tr(v):
    """v: key, level, set, photo, edit, item, new_path, old (dict or None), text, match (kind), verdicts [{opt,label,runs:[{chip,right,tip,line}]}], wrong (dict or None)."""
    c1 = photo_cell(v)
    o = v["old"]
    kind_ok = v["match"] in ("right match", "decoy rejected")
    if o and o.get("path"):
        old = f'<div class="oldp">{IMGS.th(o["path"], cap=f"{v["key"]} matched {o["id"]}")}</div>'
    else:
        old = ""
    old += (f'<div class="small">{"<span class=mono>" + esc(o["id"]) + "</span> score " if o and o.get("id") else "no match, best score "}'
            f'{format(o["score"], ".3f") if o and o.get("score") is not None else "-"} {badge("ok" if kind_ok else "bad", v["match"])}</div>')
    if v["match"] == "wrong match" and v.get("expected_old"):
        old += f'<p class="small">Should have matched:</p><div class="oldp">{IMGS.th(v["expected_old"], cap="answer key: " + rel(v["expected_old"]))}</div>'
    if v.get("text"):
        old += f'<details class="about"><summary>report page text</summary><pre class="text">{esc(v["text"])}</pre></details>'
    c2 = f'<td class="c-old">{old}</td>'
    ver = f'<div class="small">Expected: <span class="pill e-{v["edit"]}">{v["edit"]}</span></div>'
    for m in v["verdicts"]:
        chips = "".join(f'<span class="chip {"ok" if x["right"] else "bad" if x["right"] is False else "na"}" title="{esc(x["tip"])}">{esc(x["chip"])}</span>' for x in m["runs"])
        lines = "".join(f"<li>{esc(x['line'])}</li>" for x in m["runs"] if x.get("line"))
        ver += f'<div class="mrow"><span class="mname">{esc(m["label"])}</span>{chips}</div>' + (f'<details class="about"><summary>reasons</summary><ol class="reasons">{lines}</ol></details>' if lines else "")
    c3 = f'<td class="c-verd">{ver}</td>'
    w, c4 = v.get("wrong"), ""
    if w:
        c4 = (f'<td class="c-wrong"><div class="oldp">{IMGS.th(w["path"], cap="wrong report photo " + w["id"])}</div><div class="small"><span class="mono">{esc(w["id"])}</span> score {w["sim"]:.3f}</div>'
              + "".join(f'<div class="mrow"><span class="mname">{esc(x["label"])}</span><span class="chip {"ok" if x["right"] else "bad" if x["right"] is False else "na"}">{esc(x["chip"])}</span></div>'
                        f'<details class="about"><summary>reason</summary><p class="small">{esc(x["reason"])}</p></details>' for x in w["models"]) + "</td>")
    elif v.get("has_wrong"):
        c4 = '<td class="c-wrong"><span class="small">not part of the check</span></td>'
    res, tok = {}, {}
    for m in v["verdicts"]:
        for x in m["runs"]:
            if x["right"] is not None:
                res[x["opt"]] = int(x["right"])
            tok[x["opt"]] = x["token"]
    if w:
        for x in w["models"]:
            if x["right"] is not None:
                res[x["opt"]] = int(x["right"])
            tok[x["opt"]] = x["token"]
    score = v["old"]["score"] if v["old"] and v["old"].get("score") is not None else ""
    q = " ".join([v["key"], v["item"], v["edit"], v["match"], (o or {}).get("id") or ""]).lower()
    attrs = (f'data-level="{v["level"]}" data-set="{v["set"]}" data-edit="{v["edit"]}" data-item="{esc(v["item"])}" data-match="{esc(v["match"])}" data-q="{esc(q)}" '
             f'data-res="{esc(json.dumps(res))}" data-ans="{esc(json.dumps(tok))}" data-s-photo="{esc(v["key"])}" data-s-level="{LEVELS.index(v["level"]) if v["level"] in LEVELS else 9}" '
             f'data-s-edit="{v["edit"]}" data-s-item="{esc(v["item"])}" data-s-score="{score}" data-s-right="{sum(res.values())}"')
    return f'<tr class="row" {attrs}>{c1}{c2}{c3}{c4}</tr>'


VERDICT_ANS = ["same", "worse", "repaired", "cant_tell", "none"]
VERDICT_SORTS = [("photo", "photo"), ("level", "level"), ("edit", "edit type"), ("item", "item"), ("score", "match score"), ("right", "answers right")]


def verdict_browser(vrows, opts, with_wrong):
    if not vrows:
        return "<p class='note'>No per-photo data yet.</p>"
    for v in vrows:
        v["has_wrong"] = with_wrong
    head = ["New photo", "Report photo it was matched to", "Expected verdict and each run's answer"] + (["Wrong-photo check (given a different report photo)"] if with_wrong else [])
    return browser([verdict_tr(v) for v in vrows], vrows, opts, VERDICT_ANS, VERDICT_SORTS, head,
                   extra_filters=[("match", "Match", ["right match", "wrong match", "decoy rejected", "decoy matched"])])


# ---------- Test 2 (Luna) and Test 2 local ----------

def t2_models():
    r = ROOT / "results"
    c = ROOT / "runs" / "test2"
    return {"luna": dict(label="Luna (gpt-6-luna)", rdir=r / "test2", cdir=c / "luna", price=PRICE),
            "qwen3.5-4b": dict(label="Qwen3.5 4B", rdir=r / "test2_qwen3.5-4b", cdir=c / "qwen3.5-4b", price=(0, 0)),
            "gemma4-12b-it-qat": dict(label="Gemma 4 12B", rdir=r / "test2_gemma4-12b-it-qat", cdir=c / "gemma4-12b-it-qat", price=(0, 0))}


_MATCH = {}


def t2_match(level, st):
    """(report photo dict {id: {path (absolute), text}}) for one set of Test 2's saved matching."""
    k = (level, st)
    if k not in _MATCH:
        d = ROOT / "runs" / "test2" / "match" / f"{level}_{st}"
        res = read_json(d / "results.json")
        _MATCH[k] = {p["id"]: {"path": d / p["path"], "text": p.get("text", "")} for p in res.get("report", {}).get("photos", [])}
    return _MATCH[k]


def acc_of(rows, pred=lambda r: True):
    """Mean, lowest and highest run accuracy of the verdicts on real photos with a right match."""
    per = []
    for run in sorted({r["run"] for r in rows}):
        sel = [r for r in rows if r["run"] == run and r["expected"] in CLASSES and T(r["match_right"]) and pred(r)]
        if sel:
            per.append(sum(T(r["verdict_right"]) for r in sel) / len(sel))
    return (mean(per), min(per), max(per)) if per else (None, None, None)


def balanced_of(rows):
    per = []
    for run in sorted({r["run"] for r in rows}):
        rec = []
        for c in CLASSES:
            sel = [r for r in rows if r["run"] == run and r["expected"] == c and T(r["match_right"])]
            if sel:
                rec.append(sum(T(r["verdict_right"]) for r in sel) / len(sel))
        if rec:
            per.append(mean(rec))
    return mean(per)


def agree_of(rows):
    by = {}
    for r in rows:
        if r["expected"] in CLASSES and T(r["match_right"]):
            by.setdefault((r["level"], r["set"], r["photo"]), set()).add(r["verdict"])
    return sum(len(v) == 1 for v in by.values()) / len(by) if by else None


def build_t2(ctx, plan, card, keys, ref=(), rules_extra=None, done_extra=None):
    M = t2_models()
    allk = list(ref) + list(keys)
    data = {}
    for k in allk:
        data[k] = {"rows": read_csv(M[k]["rdir"] / "per_photo.csv"), "wrong": read_csv(M[k]["rdir"] / "wrong_photo.csv")}
    if not all(data[k]["rows"] for k in keys):
        return
    base = data[allk[0]]["rows"]
    photos_ = {}
    for k in allk:
        for r in data[k]["rows"]:
            pk = (r["level"], r["set"], r["photo"])
            photos_.setdefault(pk, {})[(k, int(r["run"]))] = r
    wrong = {k: {(w["level"], w["set"], w["photo"]): w for w in data[k]["wrong"]} for k in allk}
    opts = []
    for k in allk:
        opts += [(f"{k}_r{i}", f"{M[k]['label']}, run {i}") for i in (1, 2, 3)]
        if data[k]["wrong"]:
            opts.append((f"{k}_wp", f"{M[k]['label']}, wrong-photo check (right = noticed)"))
    vrows = []
    order = sorted(photos_, key=lambda pk: (LEVELS.index(pk[0]), pk[1], pk[2]))
    for pk in order:
        level, st, name = pk
        r1 = photos_[pk][(allk[0], 1)]
        rep = t2_match(level, st)
        real = r1["expected"] in CLASSES
        pick = r1["pick"] or None
        o = {"id": pick, "path": rep[pick]["path"] if pick in rep else None, "score": float(r1["score"])} if pick else {"id": None, "path": None, "score": float(r1["score"])}
        kind = ("right match" if T(r1["match_right"]) else "wrong match") if real else ("decoy rejected" if not pick else "decoy matched")
        exp_old = ROOT / r1["report_photo"] if real and r1["report_photo"] not in ("", "none") else None
        verdicts = []
        for k in allk:
            runs = []
            for i in (1, 2, 3):
                r = photos_[pk].get((k, i))
                if not r:
                    continue
                right = T(r["e2e_right"])
                v = r["verdict"]
                runs.append({"opt": f"{k}_r{i}", "chip": v if v != "none" else "no verdict", "right": right, "token": v,
                             "tip": f"run {i}: {v}" + (f" ({r['reason']})" if r["reason"] else ""),
                             "line": f"run {i}: {r['same_item'] or '-'} / {v}: {r['reason']} ({r['tokens_in'] or '-'} in, {r['tokens_out'] or '-'} out, {r['seconds'] or '-'} s)" if v != "none" else ""})
            verdicts.append({"opt": k, "label": M[k]["label"], "runs": runs})
        w = None
        if any(pk in wrong[k] for k in allk):
            wid = next(wrong[k][pk]["wrong_report_photo"] for k in allk if pk in wrong[k])
            sim = next(float(wrong[k][pk]["similarity"]) for k in allk if pk in wrong[k])
            w = {"id": wid, "path": rep[wid]["path"] if wid in rep else None, "sim": sim, "models": []}
            for k in allk:
                x = wrong[k].get(pk)
                if x:
                    w["models"].append({"opt": f"{k}_wp", "label": M[k]["label"], "chip": f"{x['same_item'] or '-'} / {x['verdict']}" + ("  noticed" if T(x["noticed"]) else "  not noticed"),
                                        "right": T(x["noticed"]) if x["noticed"] in ("True", "False") else None, "token": x["verdict"], "reason": x["reason"]})
        vrows.append({"key": key_of(level, f"{st}/{name}"), "level": level, "set": st, "photo": f"{st}/{name}", "edit": r1["expected"], "item": r1["item_id"],
                      "new_path": new_photo_path(level, f"{st}/{name}"), "old": o, "expected_old": exp_old, "text": rep.get(pick, {}).get("text", "") if pick else "", "match": kind,
                      "verdicts": verdicts, "wrong": w})
    # numbers per model
    stats = {}
    for k in keys:
        rows, wr = data[k]["rows"], data[k]["wrong"]
        real = [r for r in rows if r["expected"] in CLASSES and T(r["match_right"])]
        s = {"all": acc_of(rows), "balanced": balanced_of(rows), "agree": agree_of(rows), "n": len(real) // 3 if real else 0}
        for lv in LEVELS:
            s[lv] = acc_of(rows, lambda r, lv=lv: r["level"] == lv)
        for c in CLASSES:
            s[c] = acc_of(rows, lambda r, c=c: r["expected"] == c)
        ok = [w for w in wr if w["noticed"] in ("True", "False")]
        s["wrong"] = sum(T(w["noticed"]) for w in ok) / len(ok) if ok else None
        s["wrong_lv"] = {lv: (sum(T(w["noticed"]) for w in ok if w["level"] == lv), len([w for w in ok if w["level"] == lv])) for lv in LEVELS}
        used = [r for r in rows if r["tokens_in"] != ""]
        s["tin"], s["tout"], s["sec"] = (mean([float(r[c]) for r in used]) for c in ("tokens_in", "tokens_out", "seconds"))
        s["dist_rep"] = Counter(r["verdict"] for r in real if r["expected"] == "repaired")
        stats[k] = s
    k0 = keys[0]
    realb = [r for r in base if r["expected"] in CLASSES and T(r["match_right"]) and r["run"] == "1"]
    always = {lv: sum(r["expected"] == "same" for r in realb if lv in (r["level"], "all")) / len([r for r in realb if lv in (r["level"], "all")]) for lv in LEVELS + ["all"]}
    always_c = {"same": 1.0, "worse": 0.0, "repaired": 0.0}
    pc = lambda x: None if x is None else 100 * x  # noqa: E731
    ch = ""
    rows_lv = []
    for lv in ["all"] + LEVELS:
        rows_lv.append({"group": lv})
        for k in keys:
            m_, lo, hi = stats[k][lv]
            rows_lv.append({"label": M[k]["label"], "value": pc(m_), "lo": pc(lo), "hi": pc(hi), "text": p1(m_), "cls": MODEL_COLOR.get(k, "s1")})
        rows_lv.append({"label": "always say 'same'", "value": 100 * always[lv], "text": p1(always[lv]), "cls": "gray"})
    ch += bars("Verdict accuracy by level (mean of 3 runs; the line is the lowest to the highest run)", rows_lv)
    rows_c = []
    for c in CLASSES:
        rows_c.append({"group": f"expected: {c}"})
        for k in keys:
            m_, lo, hi = stats[k][c]
            rows_c.append({"label": M[k]["label"], "value": pc(m_), "lo": pc(lo), "hi": pc(hi), "text": p1(m_), "cls": MODEL_COLOR.get(k, "s1")})
        rows_c.append({"label": "always say 'same'", "value": 100 * always_c[c], "text": p1(always_c[c]), "cls": "gray"})
    ch += bars("Verdict accuracy by edit type, all levels", rows_c, note="Repaired edits are often subtle, so the repaired rows are partly a limit of the test photos.")
    rd = []
    for k in keys:
        tot = sum(stats[k]["dist_rep"].values()) or 1
        rd.append({"group": f"{M[k]['label']}: what it said when the expected verdict was 'repaired' (3 runs pooled)"})
        rd += [{"label": c, "value": 100 * stats[k]["dist_rep"][c] / tot, "text": f"{stats[k]['dist_rep'][c]} ({100 * stats[k]['dist_rep'][c] / tot:.0f}%)", "cls": MODEL_COLOR.get(k, "s1")} for c in ("same", "worse", "repaired", "cant_tell")]
    ch += bars("Verdicts given on 'repaired' photos", rd)
    wr_rows = []
    for k in keys:
        wr_rows.append({"group": M[k]["label"]})
        for lv in LEVELS:
            n_, d_ = stats[k]["wrong_lv"][lv]
            wr_rows.append({"label": lv, "value": 100 * n_ / d_ if d_ else 0, "text": pct(n_, d_), "cls": MODEL_COLOR.get(k, "s1")})
        wr_rows.append({"label": "all", "value": 100 * (stats[k]["wrong"] or 0), "text": p1(stats[k]["wrong"]), "cls": MODEL_COLOR.get(k, "s1")})
    ch += bars("Wrong-photo check: how often the model noticed the wrong report photo", wr_rows,
               note="Only about a quarter of the 156 'wrong' photos are truly different things, so a low number is partly the test, not only the model.")
    ch += bars("All 3 runs gave the same verdict (real photos with a right match)", [{"label": M[k]["label"], "value": pc(stats[k]["agree"]), "text": p1(stats[k]["agree"]), "cls": MODEL_COLOR.get(k, "s1")} for k in keys])
    top = tiles([(p1(stats[k]["all"][0]), f"{M[k]['label']}: verdict accuracy, mean of 3 runs") for k in keys] + [(p1(always["all"]), "always answering 'same'")]
                + [(p1(stats[k]["wrong"]), f"{M[k]['label']}: wrong photo noticed") for k in keys])
    card.update(headline=[f"{M[k]['label']}: verdict accuracy {p1(stats[k]['all'][0])} (baseline {p1(always['all'])}), wrong photo noticed {p1(stats[k]['wrong'])}" for k in keys]
                + [f"{M[k]['label']}: {stats[k]['sec']:.1f} s and {stats[k]['tin']:.0f} in / {stats[k]['tout']:.0f} out tokens per call" for k in keys[:1]])
    best = max(stats[k]["all"][0] for k in keys)
    base_acc = always["all"]
    card.update(state="bad" if best <= base_acc + 0.01 else "info",
                result=("No pass rule. " if keys[0] == "luna" else "Not usable: ") + "; ".join(f"{M[k]['label']} {p1(stats[k]['all'][0])}" for k in keys) + f" against {p1(base_acc)} for always 'same'")
    texts = {k: re.sub(r"^# .*\n", "", read_text(M[k]["rdir"] / "summary.md"), count=1) for k in keys}
    tables = md(texts[k0], 2) if len(keys) == 1 else "".join(f"<h3>{esc(M[k]['label'])}</h3>" + md(t, 3) for k, t in texts.items())
    test_page(ctx, card, plan, top=top, charts=ch, summary="x", tables_html=tables, browsers=verdict_browser(vrows, opts, True), extra_rules=rules_extra, done_extra=done_extra)
    for k in keys:
        s = stats[k]
        price = M[k]["price"]
        per_call = dollars(s["tin"], s["tout"], price)
        ctx.verdicts.append([card["name"], M[k]["label"], f"{p1(s['all'][0])} ({p1(s['all'][1])} to {p1(s['all'][2])})", p1(s["balanced"]),
                             " / ".join(p1(s[c][0]) for c in CLASSES), p1(s["agree"]), p1(s["wrong"]), f"{s['sec']:.1f}", f"{s['tin']:.0f} / {s['tout']:.0f}",
                             f"${per_call:.5f}" if price != (0, 0) else "$0", f"${per_call * 26:.4f}" if price != (0, 0) else "$0", "local, free" if price == (0, 0) else "gpt-6-luna, $0.10 in / $0.50 out per 1M"])
    if keys[0] == "luna":
        ctx.verdicts.append([card["name"], "Always say 'same' (baseline)", p1(always["all"]), "33.3%", "100.0% / 0.0% / 0.0%", "100.0%", "-", "0", "0 / 0", "$0", "$0", "no model"])
    return stats, always


# ---------- Test 1e (picked up when results/test1e exists) ----------

COLRX = re.compile(r"^(.+)_(TE|T)_([a-z_]+)$")


def t1e_options(rows):
    out = []
    for h in (rows[0] if rows else {}):
        m = COLRX.match(h)
        if m and (m.group(1), m.group(2)) not in out:
            out.append((m.group(1), m.group(2)))
    return out


def build_t1e(ctx, plan, T1E):
    d = ROOT / "results" / "test1e"
    if not d.is_dir():
        return
    summary = read_text(d / "summary.md")
    ps, vs, p2 = read_csv(d / "picker_step1.csv"), read_csv(d / "verdict_step1.csv"), read_csv(d / "per_photo.csv")
    b = {key_of(r["level"], r["photo"]): r for r in read_csv(ROOT / "results" / "test1b" / "per_photo.csv")}
    gal, emb = Gallery("t1b"), Emb(ROOT / "runs" / "test1b_cache" / "emb_megaloc.npz")
    name = lambda s: MODEL_NAME.get(s, s)  # noqa: E731
    browsers, ch, heads, tl = "", "", [], []

    def picker_rows(rs, opts_):
        out = []
        for r in rs:
            key = r["photo"] if r["photo"].count("/") == 2 else key_of(r["level"], r["photo"])
            cands = r["candidates"].split(";")
            br = b.get(key)
            ans = first_luna_answers(br, key, cands)
            for s, setup in opts_:
                if f"{s}_{setup}_choice" not in r or r[f"{s}_{setup}_choice"] in ("", None):
                    continue
                n = int(r[f"{s}_{setup}_choice"] or 0)
                pick = cands[n - 1] if n else None
                letter = r.get(f"{s}_{setup}_letter") or ("ABCDE"[n - 1] if n else "none")
                extra = ""
                if r.get(f"{s}_{setup}_seconds"):
                    extra = f" ({float(r[f'{s}_{setup}_seconds']):.0f} s, {r.get(f'{s}_{setup}_tokens_out', '?')} tokens out, {r.get(f'{s}_{setup}_thinking_chars', '?')} thinking chars" + \
                            (", ran out of context" if r.get(f"{s}_{setup}_context_full") not in (None, "", "0") else "") + ")"
                right = T(r[f"{s}_{setup}_right"]) if f"{s}_{setup}_right" in r else (pick in set((br or {}).get("acceptable_ids", "").split(";")))
                ans.append(answer_row(f"{s}_{setup}", f"{name(s)}, {setup}", f"{name(s).split()[0]} {setup}", pick, right, f"{letter} → {pick}{extra}" if pick else f"{letter}{extra}", letter if letter in "ABCDE" else "none" if letter == "none" else "invalid"))
            if br is None:
                level, st, nm = parse_key(key)
                lv, photo, ed, it = level, f"{st}/{nm}", "", ""
            else:
                lv, photo, ed, it = br["level"], br["photo"], br["expected_verdict"], br["item_id"]
            out.append(new_row(key, cands, [emb.sim(key, c) for c in cands], set(filter(None, (br or {}).get("acceptable_ids", "").split(";"))), ans, [], gal.path, lv, photo, ed, it))
        return out
    try:
        if ps:
            o = t1e_options(ps)
            browsers += "<h3>Step 1: the picker on 10 photos (thinking on)</h3>" + picker_browser(picker_rows(ps, o), [("first", "First choice (Test 1b)"), ("luna", "Luna (Test 1b)")] + [(f"{s}_{t}", f"{name(s)}, {t}") for s, t in o],
                                                                                         letters=True, answers=list("ABCDE") + ["none", "invalid"])
            bars_ = [{"label": f"{name(s)}, {t}", "value": sum(T(r[f"{s}_{t}_right"]) for r in ps), "text": f"{sum(T(r[f'{s}_{t}_right']) for r in ps)} of {len(ps)}", "cls": MODEL_COLOR.get(s, "s1")} for s, t in o]
            ch += bars(f"Picker, right of {len(ps)} (passes at 5)", bars_, vmax=max(10, len(ps)), unit="", refs=[(5, "5 needed")])
            heads += [f"Picker {r['label']}: {r['text']}" for r in bars_]
            tl += [(r["text"], f"{r['label']}: picker, passes at 5") for r in bars_[:2]]
        if p2:
            o2 = [(m.group(1), m.group(2)) for h in p2[0] if (m := re.match(r"(.+)_(TE|T)_choice$", h))]
            rows2 = picker_rows([{**r, "candidates": r["candidates"]} for r in p2], o2)
            browsers += "<h3>Step 2: the picker on all 162 scored photos (thinking on)</h3>" + picker_browser(rows2, [("first", "First choice (Test 1b)"), ("luna", "Luna (Test 1b)")] + [(f"{s}_{t}", f"{name(s)}, {t}") for s, t in o2], letters=True)
            for s, t in o2:
                m2 = mh(p2)
                heads.append(f"Step 2 {name(s)}, {t}: {pct(sum(T(r[f'{s}_{t}_right']) for r in m2), len(m2))} on mild+hard")
        if vs:
            ov = t1e_options(vs)
            vrows = []
            for r in vs:
                key = r["photo"]
                level, st, nm = parse_key(key)
                rep = t2_match(level, st)
                res = read_json(ROOT / "runs" / "test2" / "match" / f"{level}_{st}" / "results.json")
                rr = next((x for x in res.get("replaced", []) if x["name"] == nm), None)
                pid = rr["report_photo"] if rr else None
                luna = r.get("luna_run1", "none")
                runs = [{"opt": "luna_run1", "chip": luna, "right": luna == r["expected"], "token": luna, "tip": "Luna run 1 of Test 2", "line": ""}]
                verdicts = [{"opt": "luna", "label": "Luna (Test 2, run 1)", "runs": runs}]
                for s, t in ov:
                    v = r.get(f"{s}_{t}_verdict") or "failed"
                    why = ""
                    rec = (read_json(ROOT / "runs" / "test1e_cache" / s / "verdict" / t / "vlm.json") or {}).get(key) or {}
                    if rec.get("answer"):
                        why = rec["answer"].get("reason", "")
                    verdicts.append({"opt": f"{s}_{t}", "label": f"{name(s)}, {t}", "runs": [{"opt": f"{s}_{t}", "chip": v, "right": T(r[f"{s}_{t}_right"]), "token": v if v != "failed" else "none",
                                                                                                "tip": why or v, "line": f"{r.get(f'{s}_{t}_same_item', '-')} / {v}: {why}"}]})
                vrows.append({"key": key, "level": level, "set": st, "photo": f"{st}/{nm}", "edit": r["expected"], "item": b.get(key, {}).get("item_id", ""),
                              "new_path": new_photo_path(level, f"{st}/{nm}"), "old": {"id": pid, "path": rep[pid]["path"] if pid in rep else None, "score": rr["score"] if rr else None},
                              "expected_old": None, "text": rep.get(pid, {}).get("text", "") if pid else "", "match": "right match", "verdicts": verdicts, "wrong": None})
            vopts = [("luna_run1", "Luna (Test 2, run 1)")] + [(f"{s}_{t}", f"{name(s)}, {t}") for s, t in ov]
            browsers += "<h3>Step 1: verdicts on 10 real photos (thinking on)</h3>" + verdict_browser(vrows, vopts, False)
            vb = [{"label": f"{name(s)}, {t}", "value": sum(T(r[f"{s}_{t}_right"]) for r in vs), "text": f"{sum(T(r[f'{s}_{t}_right']) for r in vs)} of {len(vs)}", "cls": MODEL_COLOR.get(s, "s1")} for s, t in ov]
            vb.append({"label": "Luna run 1, same 10", "value": sum(r["luna_run1"] == r["expected"] for r in vs), "text": f"{sum(r['luna_run1'] == r['expected'] for r in vs)} of {len(vs)}", "cls": "s3"})
            vb.append({"label": "always say 'same'", "value": sum(r["expected"] == "same" for r in vs), "text": f"{sum(r['expected'] == 'same' for r in vs)} of {len(vs)}", "cls": "gray"})
            ch += bars(f"Verdicts, right of {len(vs)} (worth a full run at 7 and at most 1 behind Luna)", vb, vmax=max(10, len(vs)), unit="", refs=[(7, "7 needed")])
            heads += [f"Verdicts {r['label']}: {r['text']}" for r in vb[:-1]]
    except Exception as e:  # ponytail: Test 1e is still being written; a half-finished file must not break the whole site
        browsers += f"<p class='note'>Part of the Test 1e data could not be read yet ({esc(type(e).__name__)}: {esc(str(e))}). Run the generator again when the test has finished.</p>"
    T1E.update(headline=heads[:5] or ["Results are being written; run the generator again when Test 1e is done"], state="info" if heads else "warn",
               result="Results found" if heads else "Started, no results yet")
    test_page(ctx, T1E, plan, top=tiles(tl[:4]) if tl else "", charts=ch, summary=summary or "", browsers=browsers)


# ---------- Test 1f (picked up when results/test1f exists) ----------

NEG_SORTS = [("photo", "photo"), ("score", "top-1 score"), ("right", "cutoffs that reject it")]
CUT_CLS = ("s1", "s2", "s4")


def count_of(cell):
    m = re.match(r"(\d+)/(\d+)", cell)
    return int(m.group(1)), int(m.group(2))


def neg_tr(r, cuts, gal):
    """One negative: the photo, its #1 with its own report left out, its #1 in Test 1b (own report allowed), and matched or rejected at each cutoff."""
    s = float(r["dist_score"])
    res = {k: int(r[f"dist_matched_{k}"] != "True") for k in cuts}  # right = rejected ("no match")
    tok = {k: "rejected" if v else "matched" for k, v in res.items()}
    short = "/".join(r["photo"].split("/")[2:])
    c1 = (f'<td class="c-photo">{IMGS.th(ROOT / r["photo"], cap=short, cls="big")}<div class="meta"><b>{"calibration" if r["set"] == "cal" else "new"}</b> negative</div>'
          f'<div class="mono small">{esc(short)}</div><div class="small">{r["own_report_photos_left_out"]} photos of its own report left out</div></td>')
    c2 = (f'<td class="c-old"><div class="oldp">{IMGS.th(gal.path(r["dist_top1"]), cap=f"{short} #1 {r["dist_top1"]}")}</div>'
          f'<div class="small"><span class="mono">{esc(r["dist_top1"])}</span> score <b>{s:.3f}</b></div>'
          + "".join(f'<span class="chip {"ok" if res[k] else "bad"}" title="cutoff {cuts[k]}">{cuts[k]}: {tok[k]}</span> ' for k in cuts) + "</td>")
    old = (f'<div class="oldp">{IMGS.th(gal.path(r["t1b_dist_top1"]), cap=f"{short} #1 in Test 1b {r["t1b_dist_top1"]}")}</div>'
           f'<div class="small"><span class="mono">{esc(r["t1b_dist_top1"])}</span> score {float(r["t1b_dist_score"]):.3f}</div>') if r["t1b_dist_top1"] else '<span class="small">not in Test 1b</span>'
    c3 = f'<td class="c-old">{old}</td>'
    q = " ".join([r["photo"], r["own_report"], r["dist_top1"]]).lower()
    attrs = (f'data-level="" data-set="{r["set"]}" data-edit="negative" data-item="" data-q="{esc(q)}" data-res="{esc(json.dumps(res))}" data-ans="{esc(json.dumps(tok))}" '
             f'data-s-photo="{esc(r["photo"])}" data-s-level="9" data-s-edit="negative" data-s-item="" data-s-score="{s}" data-s-right="{sum(res.values())}"')
    return f'<tr class="row" {attrs}>{c1}{c2}{c3}</tr>'


def build_t1f(ctx, plan, T1F):
    d = ROOT / "results" / "test1f"
    summary = read_text(d / "summary.md")
    tb = find_table(summary, title_has="Three cutoffs, Meridian + distractors")
    dec = find_table(summary, header_has="total (of 202)")
    if not (tb and dec):
        return
    negs, gal = read_csv(d / "negatives.csv"), Gallery("t1b")
    rows3, luna = tb["rows"][:3], tb["rows"][3] if len(tb["rows"]) > 3 else None
    cuts = dict(zip(("app", "t1b", "new"), (r[0].split()[0] for r in rows3)))
    tot = {k: int(r[3]) for k, r in zip(("app", "new"), dec["rows"])}
    n108 = {k: count_of(r[1]) for k, r in zip(cuts, rows3)}
    nm = {"app": "the app now", "t1b": "Test 1b first choice", "new": "new"}

    def bar(r, lab, cls):
        n, t = count_of(r[1])
        lo, hi = interval(r[1].split("; ", 1)[1] if "; " in r[1] else "")
        return {"label": lab, "value": 100 * n / t, "lo": lo, "hi": hi, "text": pct(n, t), "cls": cls}
    ch = bars("Right on scored mild+hard (108 photos), distractor gallery (95% interval over scenes)",
              [bar(r, f"cutoff {cuts[k]} ({nm[k]})", c) for k, r, c in zip(cuts, rows3, CUT_CLS)] + ([bar(luna, "Luna (Test 1b)", "s3")] if luna else []),
              note="The intervals are wide because the 156 real photos are only 26 scenes. Luna is the Test 1b number, not re-run.")
    wrong = [{"group": "New negatives matched (of 40; a wrong match)"}] + [{"label": f"cutoff {cuts[k]}", "value": int(r[4].split()[0]), "text": r[4], "cls": c} for k, r, c in zip(cuts, rows3, CUT_CLS)]
    wrong += [{"group": "Decoys matched (of 6)"}] + [{"label": f"cutoff {cuts[k]}", "value": int(r[3].split()[0]), "text": r[3], "cls": c} for k, r, c in zip(cuts, rows3, CUT_CLS)]
    ch += bars("Wrong matches at each cutoff, distractor gallery", wrong, vmax=40, unit="", note="A lower cutoff matches more of them; a higher one rejects more real photos.")
    sheet = d / "matched_negatives.png"
    u = IMGS.add(sheet) if sheet.is_file() else None
    top = tiles([(p1(n108[k][0] / n108[k][1]), f"first choice, cutoff {cuts[k]} ({nm[k]}), scored mild+hard") for k in cuts]
                + [(f"{tot['new']} vs {tot['app']}", f"right of 202 (162 + 40 new negatives): cutoff {cuts['new']} against {cuts['app']}")])
    br = ((f'<h3>Negatives that were matched</h3><p class="note">Each negative on the left, its #1 on the right (distractor gallery, own report left out).</p>'
           f'<a class="th" href="{u[1]}" data-cap="Matched negatives"><img src="{u[1]}" alt="Matched negatives" style="max-width:900px;width:100%"></a>') if u else "")
    br += "<h3>The 20 calibration negatives and the 40 new negatives</h3>" + browser(
        [neg_tr(r, cuts, gal) for r in negs], [{"level": "", "set": r["set"], "edit": "negative", "item": ""} for r in negs], [(k, f"cutoff {cuts[k]}") for k in cuts],
        ["matched", "rejected"], NEG_SORTS, ["Negative", "#1 with its own report left out (and the score)", "#1 in Test 1b (own report allowed)"])
    win = tot["new"] > tot["app"]
    T1F.update(headline=[f"Distractor-gallery cutoff {cuts['new']} (Test 1b: {cuts['t1b']}); the Meridian gallery stays {cuts['app']}",
                         f"First choice on mild+hard: {pct(*n108['new'])} at {cuts['new']}, {pct(*n108['app'])} at {cuts['app']}, {pct(*n108['t1b'])} at {cuts['t1b']}",
                         f"On 162 + 40 new negatives: {tot['new']} of 202 at {cuts['new']}, {tot['app']} at {cuts['app']}"],
               state="ok" if win else "info",
               result=f"Cutoff {cuts['new']} wins {tot['new']} to {tot['app']}, so the app's cutoff changes" if win else f"{cuts['app']} stays ({tot['app']} against {tot['new']})")
    test_page(ctx, T1F, plan, top=top, charts=ch, summary=summary, browsers=br)
    for k, r in zip(cuts, rows3):
        ctx.pickers.append(["Test 1f", f"First choice (MegaLoc), cutoff {cuts[k]} ({nm[k]})", "108", pct(*n108[k]), r[1].split("; ", 1)[-1], r[2], "0.02 (embedding)", "-", "$0",
                            "distractor gallery; negatives matched without their own report"])


# ---------- the reader check ----------

def build_reader(ctx, plan, TR):
    text = read_text(ROOT / "results" / "reader_check.md")
    if not text:
        return
    t = find_table(text, header_has="**kept**")
    ch = ""
    if t:
        h = [x.strip("*") for x in t["header"]]
        ik, io = h.index("kept"), next(i for i, x in enumerate(h) if x.startswith("old photos"))
        rows_ = []
        for r in t["rows"]:
            old, kept = int(re.match(r"\d+", r[io]).group()), int(r[ik])
            rows_ += [{"group": r[0]}, {"label": "old reader", "value": old, "text": str(old), "cls": "gray"}, {"label": "new reader (kept)", "value": kept, "text": str(kept), "cls": "s1"}]
        ch = bars("Photos found per PDF: old reader and new reader", rows_, vmax=max(float(x["value"]) for x in rows_ if "value" in x), unit="")
        mer = next((r for r in t["rows"] if r[0].startswith("meridian")), None)
        TR.update(headline=["11 PDFs checked by hand, contact sheets and 10 random pages each"] + ([f"Meridian: {mer[io]} images became {mer[ik]} photos"] if mer else []) + ["Rules: near-duplicates merge, logos on 6+ pages and white charts dropped"])
    TR.update(state="ok", result="Done: no real photo wrongly merged; 37 narrow photos still missed")
    test_page(ctx, TR, plan, charts=ch, summary=text, browsers="", extra_rules=section(plan, "Reader check and UI"), done_extra="")


# ---------- overview, models page, build ----------

def simple_table(header, rows):
    th = "".join(f"<th>{esc(h)}</th>" for h in header)
    tb = "".join("<tr>" + "".join(f"<td>{esc(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table class="data simple"><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>'


def metas():
    """One dict per test: where its page lives, its date, its purpose and the options it compares."""
    return {
        "test1": dict(file="test1.html", name="Test 1", date="2026-11-30", rules="Test 1 rules (fixed", done="Milestone 3: done", src="results/test1/",
                      purpose="Do we need a VLM to match photos? Three embedders find each new photo's top 5 report photos, then three ways make the final pick.",
                      compared=["CLIP", "DINOv2", "MegaLoc", "first choice", "LightGlue", "VLM (Luna)"]),
        "test1b": dict(file="test1b.html", name="Test 1b", date="2026-12-01", rules="Test 1b rules", done="Test 1b: done", src="results/test1b/",
                       purpose="A harder Test 1: 701 distractor photos from 8 other reports in the gallery, SigLIP 2 added, and a local Qwen3.5 4B tried as a picker.",
                       compared=["CLIP", "DINOv2", "MegaLoc", "SigLIP 2", "first choice", "LightGlue", "Luna", "Qwen3.5 4B"]),
        "test1c": dict(file="test1c.html", name="Test 1c", date="2026-12-01", rules="Test 1c rules", done="Test 1c: step 1 failed", src="results/test1c/",
                       purpose="Can a clearer prompt make local Qwen3.5 4B pick the right candidate? A 20-photo check; it stops if Qwen gets fewer than 10 right.",
                       compared=["Qwen3.5 4B", "clearer number prompt"]),
        "test1d": dict(file="test1d.html", name="Test 1d", date="2026-12-01", rules="Test 1d rules", done="Test 1d: done", src="results/test1d/ (and the local Test 2 folders)",
                       purpose="Letter labels (Candidate A to E) instead of numbers for the picker, Gemma 4 12B added, and both local models run on the Test 2 verdicts.",
                       compared=["Qwen3.5 4B", "Gemma 4 12B", "letters", "numbers"]),
        "test1e": dict(file="test1e.html", name="Test 1e", date="2026-12-01", rules="Test 1e rules", done="Test 1e: done", src="results/test1e/",
                       purpose="Thinking on, and one worked example, for the local models: a 10-photo picker check and a 10-photo verdict check.",
                       compared=["Qwen3.5 4B", "Gemma 4 12B", "thinking (T)", "thinking + example (TE)"]),
        "test1f": dict(file="test1f.html", name="Test 1f", date="2026-12-01", rules="Test 1f rules", done="Test 1f: done", src="results/test1f/",
                       purpose="A fairer cutoff for MegaLoc's #1: the 'no match' examples are matched without their own report, and 40 new ones check the result.",
                       compared=["first choice (MegaLoc)", "cutoff 0.1889", "cutoff 0.2801", "new cutoff"]),
        "test2": dict(file="test2.html", name="Test 2", date="2026-11-30", rules="Test 2 rules", done="Milestone 4: done", src="results/test2/",
                      purpose="How well does the whole tool work? Matching, verdicts, whether 3 runs agree, the wrong-photo check, and cost and time (Luna, 3 runs).",
                      compared=["Luna (gpt-6-luna)", "always say 'same'"]),
        "test2local": dict(file="test2local.html", name="Test 2 local", date="2026-12-01", rules="Test 2 rules", done=None, src="results/test2_qwen3.5-4b/, results/test2_gemma4-12b-it-qat/",
                           purpose="The Test 2 verdict test with local models, free and one call at a time. Luna's answers are shown beside them.",
                           compared=["Qwen3.5 4B", "Gemma 4 12B", "Luna (reference)"]),
        "reader": dict(file="reader.html", name="Reader check", date="2026-11-30", rules=None, done=None, src="results/reader_check.md",
                       purpose="Check the PDF report reader by hand on all 11 downloaded PCAs: how many photos it finds, and whether any real photo is merged or missed.",
                       compared=["old reader", "new reader"]),
    }


NAV_ORDER = ["test1", "test1b", "test1c", "test1d", "test1e", "test1f", "test2", "test2local", "reader"]
TIME_ORDER = ["test1", "test2", "reader", "test1b", "test1c", "test1d", "test2local", "test1e", "test1f"]


def overview(ctx, plan_note):
    by_date = [c for k in TIME_ORDER for c in ctx.cards if c["key"] == k]
    tl = "".join(f'<li class="{c["state"]}"><span class="d">{esc(c["date"])}</span><br><a href="{c["file"]}"><b>{esc(c["name"])}</b></a>: {esc(c["result"])}</li>' for c in by_date)
    cs = ""
    for c in [x for k in NAV_ORDER for x in ctx.cards if x["key"] == k]:
        cs += (f'<div class="card"><h3><a href="{c["file"]}">{esc(c["name"])}</a></h3><div class="meta-line">{esc(c["date"])} · {badge(c["state"], c["result"])}</div>'
               f'<p class="purpose">{esc(c["purpose"])}</p><div class="chips">{"".join(f"<span class=opt>{esc(x)}</span>" for x in c["compared"])}</div>'
               f'<ul>{"".join(f"<li>{esc(h)}</li>" for h in c["headline"])}</ul>'
               f'<div class="links"><a href="{c["file"]}">Open the page</a> · files: <code>{esc(c["src"])}</code></div></div>')
    body = ('<h1>Re-Walk: every test so far</h1><p class="lead">Re-Walk brings the photos in a Property Condition Assessment report up to date. These pages show each test: what it was for, '
            'its rules, the photos that went in, what each model answered, whether it was right, and the numbers.</p>'
            '<p class="note"><b>Read this first.</b> The new photos are AI-edited copies of 26 report photos (and AI re-shoots at 15 and 30 degrees), so every number rests on 26 scenes and is likely easier than field photos. '
            'This site is built from <code>plan.md</code>, <code>results/</code> and the caches in <code>runs/</code>. It never calls a model.</p>'
            f'<h2 style="border:0">Timeline</h2><ol class="timeline">{tl}</ol><h2>The tests</h2><div class="cards">{cs}</div>'
            '<p class="note">Compare models and options side by side on the <a href="models.html">Models and options</a> page.</p>')
    return body


def models_page(ctx):
    intro = ('<h1>Models and options</h1><p class="lead">The same options across tests, side by side. Be careful comparing rows from different tests: the galleries, prompts and model versions differ '
             '(for example Test 1 and Test 1b used different Luna versions, and the 20-photo checks are not the 108-photo numbers).</p>')
    e = simple_table(["Test", "Embedder", "Gallery", "Top-1 (real photos, mild+hard)", "Top-5", "Right with cutoff (all 108)", "Cutoff", "No-match AUROC (scored)", "Time", "Peak GPU MB"], ctx.embedders)
    p = simple_table(["Test", "Option", "Photos", "Right", "95% interval (%)", "Right on all 162", "Seconds per call", "Tokens in / out per call", "Dollars per call", "Note"], ctx.pickers)
    v = simple_table(["Test", "Model", "Verdict accuracy, mean of 3 runs (lowest to highest)", "Balanced accuracy", "Same / worse / repaired", "All 3 runs agree", "Wrong photo noticed",
                      "Seconds per call", "Tokens in / out per call", "Dollars per call", "Dollars per 26-item report", "Note"], ctx.verdicts)
    return (intro + '<h2 id="embedders">Embedders (find the top 5)</h2><p class="note">"Right" counts are on the scored mild+hard photos; top-1 and top-5 use the real photos only, "right with cutoff" includes the decoys.</p>' + e
            + '<h2 id="pickers">Pickers (make the final pick from the top 5)</h2><p class="note">Seconds, tokens and dollars come from the recorded usage of each call. "-" means not recorded. Luna costs $0.10 in and $0.50 out per 1M tokens (gpt-6-luna); local models are free.</p>' + p
            + '<h2 id="verdicts">Verdict models (same, worse, repaired)</h2><p class="note">Scored on real photos with a right match. The baseline is always answering "same". "Wrong photo noticed" is the share of wrong report photos the model flagged (higher is better).</p>' + v)


def build(root=None):
    """Write the whole site. Returns {pages, images, bytes}."""
    global ROOT, OUT, IMGS
    if root is not None:
        ROOT = Path(root)
        OUT = ROOT / "runs" / "test_site"
    assert OUT.name == "test_site" and OUT.resolve().is_relative_to(ROOT.resolve() / "runs"), "refusing to write outside runs/test_site"
    IMGS = Images()
    _AK.clear()
    _MATCH.clear()
    plan = read_text(ROOT / "plan.md")
    ctx, M = Ctx(), metas()
    for k, m in M.items():
        m.update(key=k, headline=[], state="info", result="")
    latest = max([f.stat().st_mtime for d in (ROOT / "results", ) if d.is_dir() for f in d.rglob("*") if f.is_file()] or [0])
    from datetime import datetime
    LAST_BUILD["note"] = f"Data as of {datetime.fromtimestamp(latest):%Y-%m-%d %H:%M} (newest file in results/)." if latest else ""
    t1d_rules = section(plan, "Test 1d rules")
    step3 = re.search(r"^- \*\*Step 3, local verdicts.*?(?=^- \*\*|\Z)", t1d_rules, re.S | re.M)
    d1d = section(plan, "Test 1d: done")
    i3 = d1d.find("**Step 3: local verdicts")
    t2rules = section(plan, "Test 2 rules")
    build_t1(ctx, plan, M["test1"])
    build_t1b(ctx, plan, M["test1b"])
    build_t1c(ctx, plan, M["test1c"])
    build_t1d(ctx, plan, M["test1d"])
    build_t1e(ctx, plan, M["test1e"])
    build_t1f(ctx, plan, M["test1f"])
    build_t2(ctx, plan, M["test2"], ["luna"])
    build_t2(ctx, plan, M["test2local"], ["qwen3.5-4b", "gemma4-12b-it-qat"], ref=["luna"],
             rules_extra=t2rules + ("\n\n**What changes for the local runs (from the Test 1d rules):**\n\n" + step3.group(0) if step3 else ""), done_extra=d1d[i3:] if i3 >= 0 else "")
    build_reader(ctx, plan, M["reader"])
    built = {c["key"] for c in ctx.cards}
    pages_nav = [("index.html", "Overview"), ("howto.html", "How it works")] + [(M[k]["file"], M[k]["name"]) for k in NAV_ORDER if k in built] + [("models.html", "Models and options")]
    OUT.mkdir(parents=True, exist_ok=True)
    start = '<p class="lead">New here? Start with <a href="howto.html">How it works</a>: the flow of the tool, what embedders and pickers are, and what each test checks.</p>'
    files = {"index.html": page("index.html", "Overview", start + overview(ctx, ""), pages_nav),
             "howto.html": page("howto.html", "How it works", howto_page(), pages_nav),
             "models.html": page("models.html", "Models and options", models_page(ctx), pages_nav)}
    for fname, name, body in ctx.pages:
        files[fname] = page(fname, name, body, pages_nav)
    for f in OUT.glob("*.html"):  # a page of an earlier run that no longer exists
        if f.name not in files:
            f.unlink()
    for fname, text in files.items():
        (OUT / fname).write_text(text, encoding="utf-8")
    n_img = IMGS.write(OUT)
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    return {"pages": len(files), "images": n_img, "bytes": size}


def main():
    res = build()
    print(f"Wrote {res['pages']} pages and {res['images']} images ({res['bytes'] / 2**20:.1f} MB) to {rel(OUT)}")
    print(f"Open {rel(OUT / 'index.html')}")


if __name__ == "__main__":
    main()
