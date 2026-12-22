const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
function readFunction(name) {
  return html.match(new RegExp('^function ' + name + '\\([^\\n]*\\) \\{[\\s\\S]*?^\\}', 'm'))[0];
}
const recognize = vm.runInNewContext(readFunction('parseMap') + '\n' +
  readFunction('recognizeScreenshot') + '\nrecognizeScreenshot');
const rows = fs.readFileSync(path.join(__dirname, '..', 'puzzles/generated-9.txt'), 'utf8').trim().split(/\r?\n/);
const colors = {
  A:'#8cd57e', B:'#8a7ada', C:'#a96e4c', D:'#3aaac0', E:'#cda502',
  F:'#d37090', G:'#faa05a', H:'#fbd984', I:'#2c8d54'
};

function screenshot(layout, copies = 1) {
  const pitch = 20, side = 18, size = layout.length*pitch + 24;
  const width = size*copies, height = size+48, data = new Uint8ClampedArray(width*height*4).fill(255);
  for (let b = 0; b < copies; b++) {
    for (let r = 0; r < layout.length; r++) {
      for (let c = 0; c < layout.length; c++) {
        const fill = colors[layout[r][c]];
        if (!fill) continue;
        const rgb = fill.slice(1).match(/../g).map(pair => parseInt(pair,16));
        for (let y = 0; y < side; y++) {
          for (let x = 0; x < side; x++) {
            const inside = x >= 3 && y >= 3 && x < side-3 && y < side-3;
            if (r === 0 && c === 0 && inside && (Math.abs(x-y)<=1 || Math.abs(x+y+1-side)<=1)) continue;
            data.set(rgb, 4*((32+r*pitch+y)*width + b*size+12+c*pitch+x));
          }
        }
      }
    }
  }
  return {width,height,data};
}

const board = recognize(screenshot(rows));
assert.equal(board.rows.length, rows.length);
for (const [r,row] of rows.entries()) {
  for (const [c,color] of [...row].entries()) assert.equal(board.colors[board.rows[r][c]], colors[color]);
}

// A large cat covers the center, leaving a three-pixel border of the tile.
// Compression can also tint the bright gap enough to connect adjacent tiles.
const marked = screenshot(rows);
for (let y=3; y<15; y++) {
  for (let x=3; x<15; x++) {
    const offset = 4*((32+y)*marked.width+12+20+x);
    marked.data.set(y<10 ? [30,30,30] : [245,245,245],offset);
  }
}
assert.deepEqual(recognize(marked),board);
for (const x of [30,31]) marked.data.set([246,242,196],4*(40*marked.width+x));
assert.deepEqual(recognize(marked),board);

function replaceFirstCell(label) { return [label+rows[0].slice(1), ...rows.slice(1)]; }
assert.throws(() => recognize(screenshot(replaceFirstCell('G'))), /complete square board/);
assert.throws(() => recognize(screenshot(replaceFirstCell('.'))), /complete square board/);
assert.throws(() => recognize(screenshot(rows,2)), /multiple boards/i);
console.log('Screenshot import passed for a marked board, disconnected regions, missing tiles and multiple boards.');
