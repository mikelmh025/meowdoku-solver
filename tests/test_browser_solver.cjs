const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const read = name => fs.readFileSync(path.join(__dirname, '..', name));
const html = read('index.html').toString();
const script = html.slice(html.indexOf('function check(rows,values)'), html.indexOf('async function toggleSolve('));
const {liveHint, buildPlayback} = vm.runInNewContext(script + '\n({liveHint, buildPlayback})', {DOMException, setTimeout});
const records = require('./deductions.json');
const boards = vm.runInNewContext(html.slice(html.indexOf('const boards ='), html.indexOf('const bundledBoardCount')) + 'boards');

function position(record) {
  const n = record.rows.length;
  return Array.from({length:n*n}, (_,i) => {
    const options = record.residual[Math.floor(i/n)], bit = 1 << (i%n);
    if (options===bit) return 'cat';
    return options&bit ? '' : 'cross';
  });
}

async function test() {
  for (const rule of ['hall','pair','triple','probe1','probe']) {
    const board = records[rule];
    const hint = await liveHint(board.rows, position(board));
    assert.equal(hint.rule, rule);
    assert.equal(hint.action, 'cross');
    assert(hint.targets.length>0);
    for (const i of hint.targets) {
      assert.notEqual(i%board.rows.length+1, board.columns[Math.floor(i/board.rows.length)]);
    }
  }

  for (const board of boards) {
    const blank = Array(board.rows.length**2).fill('');
    const playback = await buildPlayback(board.rows, blank, board.trace, () => false);
    assert.ok(playback, board.name);
    if (board.exampleCats) {
      const cats = playback.frames.at(-1).values.flatMap((v,i) => v==='cat' ? [i%board.rows.length+1] : []);
      assert.equal(cats.join(','), '8,6,2,5,3,1,4,7');
      for (const [r,c] of board.exampleCats) assert.equal(cats[r-1],c);
    }
  }

  const rows = read('puzzles/challenge-14.txt').toString().trim().split(/\r?\n/);
  const start = Array(rows.length**2).fill('');
  const playback = await buildPlayback(rows, start, null, () => false);
  assert.equal(playback.title, 'Solver playback');
  assert(playback.frames.every(frame => !frame.reason.startsWith('Search found')));
  const cats = playback.frames.at(-1).values.flatMap((v,i) => v==='cat' ? [i%rows.length+1] : []);
  assert.equal(cats.join(','), '12,8,1,13,5,3,11,7,14,9,4,2,10,6');
  assert(start.every(v => v===''));
  console.log('All five deductions verified on generated positions. The live challenge replay reached the independently verified solution.');

  const ambiguous = ['AAAA','BBBB','CCCC','DDDD'];
  const alternatives = await buildPlayback(ambiguous, Array(16).fill(''), null, () => false);
  assert(alternatives.frames.some(frame => frame.reason.startsWith('Search found')));
}

test().catch(error => { console.error(error); process.exitCode = 1; });
