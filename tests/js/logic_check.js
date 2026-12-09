// Run by tests/test_logic_js.py. Plain asserts; exits non-zero on the first failure.
const assert = require('assert');
const RW = require('../../rewalk/static/logic.js');

const v = (verdict, extra = {}) => ({ same_item: 'yes', verdict, reason: 'r', ...extra });

// triage
assert.strictEqual(RW.triage({ verdict: v('worse'), flags: [] }), 'fine');
assert.strictEqual(RW.triage({ verdict: v('worse') }), 'fine');
assert.strictEqual(RW.triage({ verdict: v('same'), flags: ['AI says same'] }), 'needs');
assert.strictEqual(RW.triage({ verdict: null, flags: [] }), 'needs');
assert.strictEqual(RW.triage({ flags: [] }), 'needs');
assert.strictEqual(RW.triage({ verdict: { error: 'boom' }, flags: [] }), 'needs');

// aiVerdict
assert.strictEqual(RW.aiVerdict({ verdict: v('repaired') }), 'repaired');
assert.strictEqual(RW.aiVerdict({ verdict: null }), null);
assert.strictEqual(RW.aiVerdict({ verdict: { error: 'boom' } }), null);

// reviewBody
assert.deepStrictEqual(RW.reviewBody('use', 'worse', 'worse'), { status: 'accepted' });
assert.deepStrictEqual(RW.reviewBody('use', null, 'worse'), { status: 'accepted' });
assert.deepStrictEqual(RW.reviewBody('use', 'repaired', 'worse'), { status: 'changed', verdict: 'repaired' });
assert.deepStrictEqual(RW.reviewBody('use', 'same', null), { status: 'changed', verdict: 'same' });  // verdicts were off: any chosen condition is a change
assert.deepStrictEqual(RW.reviewBody('keep', 'worse', 'worse'), { status: 'wrong_match', match: 'none' });
assert.deepStrictEqual(RW.reviewBody('wrong', null, 'worse', undefined), { status: 'wrong_match', match: 'none' });
assert.deepStrictEqual(RW.reviewBody('wrong', null, 'worse', 'p018_2'), { status: 'wrong_match', match: 'p018_2' });

// stateOf
assert.strictEqual(RW.stateOf(undefined), null);
assert.strictEqual(RW.stateOf({ status: 'accepted' }), 'use');
assert.strictEqual(RW.stateOf({ status: 'changed', verdict: 'same' }), 'use');
assert.strictEqual(RW.stateOf({ status: 'wrong_match', match: 'none' }), 'keep');
assert.strictEqual(RW.stateOf({ status: 'wrong_match' }), 'keep');
assert.strictEqual(RW.stateOf({ status: 'wrong_match', match: 'p1' }), 'wrong');

// nextUndecided
assert.strictEqual(RW.nextUndecided(['a', 'b', 'c'], { b: {} }, 'a'), 'c');
assert.strictEqual(RW.nextUndecided(['a', 'b', 'c'], { a: {}, c: {} }, 'c'), 'b');  // wraps
assert.strictEqual(RW.nextUndecided(['a', 'b', 'c'], { a: {}, b: {}, c: {} }, 'a'), null);
assert.strictEqual(RW.nextUndecided(['a', 'b'], {}, null), 'a');
assert.strictEqual(RW.nextUndecided([], {}, 'a'), null);

// runSteps
const lines = ['Reading the report', 'Report dated 2026-02-20: 72 photos on 54 pages', 'Reading the new photos',
  '25 usable photos, 0 set aside', 'Matching with megaloc + first', 'Verdict 3/25: p018_1'];
const steps = RW.runSteps(lines, 25);
assert.strictEqual(steps.length, 5);
assert.deepStrictEqual(steps.map((s) => s.state), ['done', 'done', 'done', 'active', 'waiting']);
assert.strictEqual(steps[3].detail, 'Checked 3 of 25');
assert.deepStrictEqual(RW.runSteps([], 0).map((s) => s.state), ['waiting', 'waiting', 'waiting', 'waiting', 'waiting']);
assert.deepStrictEqual(RW.runSteps(lines.slice(0, 1)).map((s) => s.state), ['active', 'waiting', 'waiting', 'waiting', 'waiting']);
const unknown = RW.runSteps(['Reading the report', 'Report dated 2026-02-20: 1 photos on 1 pages', 'Something new from the pipeline']);
assert.strictEqual(unknown.every((s) => s.state !== 'active') || unknown.find((s) => s.state === 'active').detail === 'Something new from the pipeline', true);
const noAi = RW.runSteps([...lines.slice(0, 5), 'Done: runs/x/report.html'], 25);  // verdicts off: no "Verdict n/N" lines
assert.deepStrictEqual(noAi.map((s) => s.state), ['done', 'done', 'done', 'done', 'done']);
assert.strictEqual(noAi[3].detail, 'Skipped');
const full = RW.runSteps([...lines, 'Done: runs/x/report.html'], 25);
assert.deepStrictEqual(full.map((s) => s.state), ['done', 'done', 'done', 'done', 'done']);
assert.strictEqual(full[3].detail, 'Checked 25 of 25');

// isTyping
assert.strictEqual(RW.isTyping({ tagName: 'TEXTAREA' }), true);
assert.strictEqual(RW.isTyping({ tagName: 'INPUT' }), true);
assert.strictEqual(RW.isTyping({ tagName: 'SELECT' }), true);
assert.strictEqual(RW.isTyping({ tagName: 'DIV', isContentEditable: true }), true);
assert.strictEqual(RW.isTyping({ tagName: 'BUTTON' }), false);
assert.strictEqual(RW.isTyping(null), false);

// itemName
assert.strictEqual(RW.itemName({ id: 'p1', caption: 'Roof, Poor', pages: [3] }), 'Roof, Poor');
assert.strictEqual(RW.itemName({ id: 'p1', caption: '  ', pages: [3, 9] }), 'Photo on page 3');
assert.strictEqual(RW.itemName({ id: 'p1', pages: [] }), 'Photo p1');

console.log('logic ok');

// Final review fixes: a range input is not typing; a PDF is out of date when a decision came after it or one was undone
assert.strictEqual(RW.isTyping({ tagName: 'INPUT', type: 'range' }), false);
assert.strictEqual(RW.isTyping({ tagName: 'INPUT', type: 'text' }), true);
assert.strictEqual(RW.pdfStale({ p1: { at: '2026-12-09T10:00:00' } }, { at: '2026-12-09T10:05:00' }, 1), false);
assert.strictEqual(RW.pdfStale({ p1: { at: '2026-12-09T10:06:00' } }, { at: '2026-12-09T10:05:00' }, 1), true);   // changed after the build
assert.strictEqual(RW.pdfStale({ p1: { at: '2026-12-09T10:00:00' } }, { at: '2026-12-09T10:05:00' }, 2), true);   // one was undone
assert.strictEqual(RW.pdfStale({}, {}, 2), false);                                                              // never built
console.log('final-review checks ok');
assert.strictEqual(RW.pdfStale({ p1: { at: '2026-12-09T10:05:00' } }, { at: '2026-12-09T10:05:00' }, 1), true);   // same second: err toward "rebuild"
console.log('tie ok');
