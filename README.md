# Meowdoku Solver

Paste a screenshot for a step-by-step solution or generate a fresh puzzle to play. The entire solver runs offline in a single HTML file. A Python command line tool can also solve, generate and check boards.

[**Open the solver**](https://mikelmh025.github.io/meowdoku-solver/) · [Download ZIP](https://github.com/mikelmh025/meowdoku-solver/archive/refs/heads/main.zip) · [Python quick start](#python-quick-start) · [中文说明](docs/zh.md)

![A five-by-five puzzle and its solution with cats in columns 2, 4, 1, 3 and 5](docs/example.svg)

Place one cat in each row, column and colored region. Cats cannot touch, even diagonally. In the [example above](puzzles/generated-5.txt), the red and yellow regions each have just one square. Those two cats leave only the middle square available in row four.

## Try it in your browser

1. [Open the browser app](https://mikelmh025.github.io/meowdoku-solver/). For offline use, unzip the download and open `index.html` in a browser. You can also open the copy in a clone of this repository.
2. Paste or drop a screenshot, or choose **Solve screenshot** to pick an image. For screenshots, include the entire grid with white gaps between tiles. The reader extracts the colors and starts from the empty board.
3. Choose **Next hint** for a single deduction or **Solve board** to see the answer. Use the slider to review each step. **Back to my board** restores your moves and notes.
4. Under **Generate new level**, pick a size from 4 × 4 to 10 × 10 and click **Generate**. Each board has connected regions and exactly one solution. Each new puzzle gets its own name. Select the name above the grid to switch boards without losing moves during this session.
5. To keep a puzzle after reloading, choose **Settings → Board files → Save board**. **Open board** reads the saved text file as an empty puzzle. Only the region layout is saved. **Play example** opens the [5 × 5 example](puzzles/generated-5.txt).

Choose **How to play** for illustrated rules, controls and keyboard shortcuts. The practice board starts with three example cats. Choose **Reset** to clear them. On macOS you can double-click `Start-Meowdoku.command` to run a local preview at `http://127.0.0.1:8794/index.html` with Python 3. Keep the Terminal window open while playing and press Control+C to stop the server.

Images stay on your device. When browser storage is available, the solver remembers the imported layout, colors and file name locally. It does not store the image itself.

## Python quick start

Use Python 3.9 or later. No packages to install.

```sh
git clone https://github.com/mikelmh025/meowdoku-solver.git
cd meowdoku-solver
python3 meowdoku.py solve puzzles/generated-5.txt
```

```json
{"status": "solved", "columns": [2, 4, 1, 3, 5]}
```

Read the columns from the top row down, starting at 1 on the left. The first cat is in row 1, column 2. Each letter in the input identifies one connected region. For an N × N grid, use N different uppercase letters, one character per square.

```text
CCCBB
CCDBB
EDDBB
DDDBB
DDBBA
```

| Command after `python3 meowdoku.py` | Result |
| --- | --- |
| `solve puzzles/challenge-14.txt` | Find one completion using exact search. |
| `count puzzles/generated-5.txt` | Report `none`, `unique` or `multiple`, stopping at the second solution. |
| `verify puzzles/generated-5.txt 2 4 1 3 5` | Check a proposed answer directly. |
| `logic puzzles/generated-8.txt --trace` | Show the deductions the Python rules can prove. |
| `generate 8 --seed 42` | Print a unique puzzle. Supported sizes range from 4 to 10. |

For `solve`, exit codes are 0 for a solution, 1 for an impossible board and 2 for invalid input.

## Save and replay deductions

```sh
python3 meowdoku.py logic puzzles/generated-8.txt --trace > proof.json
python3 meowdoku.py replay puzzles/generated-8.txt proof.json
```

The replay accepts the complete output of `logic --trace` or a JSON array of actions. It rechecks every deduction against the current board and compares any recorded `status`, `cats` and `steps` with the recomputed summary. The sample above finishes in nine steps.

A valid proof can stop early. Replay reports `partial` if there are unfinished units. If a proven deduction leaves a unit with no candidates, both commands report `contradiction` and the proof ends there. Interactive moves still reject that state.

Replay exits with code 0 for a solved board, 1 for a partial proof or contradiction, and 2 for invalid input or an unsupported deduction. Reserve the `.jsonl` extension for recorded agent sessions.

## How it works

The Python solver searches row by row. Bit masks track used columns and regions, and the previous row blocks the two adjacent diagonals. The separate `logic` command uses forced placements, locks, common conflicts and Hall sets. A `stuck` result means these rules ran out of moves. Use `solve` to finish.

The browser adds case analysis on boards up to 16 × 16 and labels steps that require search. Five built-in examples have worked solutions. The [14 × 14 challenge](puzzles/challenge-14.txt) runs live.

For an interactive agent, start `python3 meowdoku.py session puzzles/generated-5.txt --mode blind --record moves.jsonl`. Send one JSON object per line, starting with `{"tool":"observe"}`. Try `{"tool":"place","cell":[3,1]}` and inspect the changed candidates. Replay the log with `python3 meowdoku.py replay puzzles/generated-5.txt moves.jsonl`.

## Tests

Python checks the example answers, uniqueness, invalid input and replay. The browser logic and screenshot tests use Node.js 22 with synthetic images and generated boards.

```sh
python3 -m unittest -v
node tests/test_browser_solver.cjs
node tests/test_screenshot.cjs
node tests/test_generator.cjs
```

Independent fan project with its own interface, illustrations and generated practice boards. Released under the [MIT License](LICENSE).
