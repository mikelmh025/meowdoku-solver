const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const generator = html.slice(html.indexOf('function parseMap'), html.indexOf('const screenshotStore'));
const logic = html.slice(html.indexOf('function check(rows,values)'),html.indexOf('async function toggleSolve('));
const {newLevelName, boardTitle, generateLevel, countSolutions, layoutKey, parseMap, buildPlayback, check} =
  vm.runInNewContext(generator + logic +
    '\n({newLevelName, boardTitle, generateLevel, countSolutions, layoutKey, parseMap, buildPlayback, check})', {DOMException, setTimeout});

// Independently enumerate legal columns row by row instead of using the
// generator's region ordering or its bit masks.
function countByRow(rows, columns = [], colors = new Set()) {
  const r = columns.length;
  if (r === rows.length) return 1;
  let total = 0;
  for (const [c, color] of [...rows[r]].entries()) {
    if (columns.includes(c) || colors.has(color) || Math.abs(c - columns[r-1]) === 1) continue;
    columns.push(c);
    colors.add(color);
    total += countByRow(rows, columns, colors);
    colors.delete(color);
    columns.pop();
    if (total >= 2) return 2;
  }
  return total;
}

async function test() {
  const existing = vm.runInNewContext(html.slice(html.indexOf('const boards ='),html.indexOf('const bundledBoardCount'))+'boards');
  const titles = new Set(existing.map(b=>boardTitle(b.name)));
  assert.equal(titles.size, existing.length);
  // Cross the first 400 combinations and check that the picker stays unambiguous.
  for (let i=0; i<410; i++) {
    const n = 4+i%7;
    const name = newLevelName(existing,n);
    const title = boardTitle(name);
    assert.ok(title.includes('’s '));
    assert.equal(name, title+' · '+n+' × '+n);
    assert.ok(!titles.has(title), title);
    titles.add(title);
    existing.push({name});
  }
  for (const n of [3, 11, 5.5, NaN]) assert.throws(()=>generateLevel(n), /size/);
  assert.equal(countSolutions(['AAAA','BBBB','CCCC','DDDD']), 2);
  assert.equal(countSolutions(['ABCC','CCCC','CCCC','DDDD']), 0);
  for (let n=4; n<=10; n++) {
    let previous;
    for (let sample=0; sample<5; sample++) {
      const rows = generateLevel(n, previous);
      assert.equal(rows.length, n);
      assert.deepEqual(parseMap(rows.join('\n')), rows);
      assert.notEqual(layoutKey(rows), previous);
      previous = layoutKey(rows);
      assert.equal(countByRow(rows), 1, rows.join('\n'));
      const playback = await buildPlayback(rows, Array(n*n).fill(''), null, ()=>false);
      assert.ok(playback, rows.join('\n'));
      assert.equal(check(rows, playback.frames.at(-1).values).kind, 'win');
    }
  }
  console.log('Generated levels from 4 × 4 to 10 × 10 passed connectivity, uniqueness and solver playback checks.');
}
test().catch(error => { console.error(error); process.exitCode = 1; });
