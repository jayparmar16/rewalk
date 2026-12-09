// Pure helpers shared by index.html and review.html. No DOM access here, so Node can check them (tests/js/logic_check.js).
const RW = (() => {
  const STEPS = ['Read the report', 'Check photo dates', 'Match photos to the report', 'Check condition with AI', 'Ready for you'];

  // "Needs you": anything the app flagged, a failed verdict, or no verdict at all (verdicts were off).
  // ponytail: one place for the rule; a later "5 of 5 looks agree" signal is added here.
  const triage = (row) => (row.flags && row.flags.length) || !row.verdict || row.verdict.error ? 'needs' : 'fine';

  const aiVerdict = (row) => (row.verdict && row.verdict.verdict) || null;

  // choice: "use" | "keep" | "wrong". The body for POST /api/runs/<id>/review.
  const reviewBody = (choice, condition, ai, match) => {
    if (choice === 'use') return !condition || condition === ai ? { status: 'accepted' } : { status: 'changed', verdict: condition };
    return { status: 'wrong_match', match: choice === 'wrong' && match ? match : 'none' };
  };

  // What a saved review means for the queue: "use" (new photo goes in), "keep" (old photo stays), "wrong" (re-picked to another report photo).
  const stateOf = (review) => {
    if (!review) return null;
    if (review.status === 'accepted' || review.status === 'changed') return 'use';
    return review.match && review.match !== 'none' ? 'wrong' : 'keep';
  };

  // The first id after currentId (wrapping) with no review; null when every id is decided.
  const nextUndecided = (order, reviews, currentId) => {
    const at = order.indexOf(currentId);
    for (let k = 1; k <= order.length; k++) {
      const id = order[(at + k) % order.length];
      if (!reviews[id]) return id;
    }
    return null;
  };

  // The pipeline's progress lines are free text; known prefixes move the five steps, anything else shows under the active one.
  const runSteps = (lines, total) => {
    const st = STEPS.map((label) => ({ label, state: 'waiting', detail: 'Waiting' }));
    const set = (i, state, detail) => { st[i].state = state; st[i].detail = detail; };
    let all = total;
    for (const raw of lines || []) {
      const l = String(raw);
      let m;
      if (l.startsWith('Reading the report')) set(0, 'active', l);
      else if (l.startsWith('Report dated')) set(0, 'done', l.replace(/^Report dated [^:]*: /, ''));
      else if (l.startsWith('Reading the new photos')) set(1, 'active', l);
      else if (/usable photos/.test(l)) set(1, 'done', l);
      else if (l.startsWith('Matching with')) set(2, 'active', l);
      else if ((m = /^Verdict (\d+)\/(\d+)/.exec(l))) {
        all = Number(m[2]);
        set(2, 'done', 'Matched');
        set(3, 'active', 'Checked ' + m[1] + ' of ' + m[2]);
      } else if (l.startsWith('Done:')) {
        for (let i = 0; i < 3; i++) st[i].state = 'done';
        set(3, 'done', st[3].state === 'waiting' ? 'Skipped' : 'Checked ' + all + ' of ' + all);
        set(4, 'done', 'Sorted: what needs you first');
      } else {
        const a = st.find((s) => s.state === 'active');
        if (a) a.detail = l;
      }
    }
    return st;
  };

  // Keys are ignored while the engineer types a note.
  const isTyping = (t) => !!t && ((t.tagName === 'INPUT' && t.type !== 'range') || ['TEXTAREA', 'SELECT'].includes(t.tagName) || t.isContentEditable === true);  // the compare slider keeps focus after a drag and is not typing

  // A built PDF is out of date when a decision came after it, or a photo was undecided since.
  const pdfStale = (reviews, made, total) => !!(made && made.at) && (Object.keys(reviews).length < total || Object.values(reviews).some((r) => (r.at || '') >= made.at));

  const itemName = (p) => ((p.caption || '').trim()) || (p.pages && p.pages.length ? 'Photo on page ' + p.pages[0] : 'Photo ' + p.id);

  return { triage, aiVerdict, reviewBody, stateOf, nextUndecided, runSteps, isTyping, pdfStale, itemName };
})();

if (typeof module !== 'undefined') module.exports = RW;
else window.RW = RW;
