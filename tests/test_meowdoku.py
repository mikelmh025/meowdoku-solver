import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from factory import count_solutions, generate, solve, validate_layout, verify
from helper import State
from meowdoku import AgentSession, read_board, replay_session, run_logic


ROOT = Path(__file__).resolve().parents[1]
BOARDS = {
    "two-case-7": [4, 2, 6, 3, 1, 5, 7],
    "challenge-14": [12, 8, 1, 13, 5, 3, 11, 7, 14, 9, 4, 2, 10, 6],
    "generated-5": [2, 4, 1, 3, 5],
    "generated-7": [6, 3, 7, 4, 2, 5, 1],
    "generated-8": [1, 6, 8, 3, 5, 2, 7, 4],
    "generated-9": [5, 7, 3, 6, 1, 9, 4, 8, 2],
}


class MeowdokuTests(unittest.TestCase):
    def test_examples_and_uniqueness(self):
        for name, columns in BOARDS.items():
            with self.subTest(name=name):
                rows = read_board(ROOT / "puzzles" / (name + ".txt"))
                self.assertTrue(verify(rows, columns))
                self.assertEqual(count_solutions(rows), 1)
                self.assertEqual(solve(rows), columns)
                if name.startswith("generated"):
                    seed = 42 if len(rows) == 8 else 1200 + len(rows)
                    self.assertEqual(generate(len(rows), seed), rows)
                    state, _ = run_logic(rows)
                    self.assertTrue(state.solved())
                    self.assertEqual([c for _, c in state.candidates()["cats"]], columns)

    def test_cli_solve(self):
        with tempfile.TemporaryDirectory() as directory:
            board = Path(directory) / "map.txt"
            for layout, code, expected in [
                ("AA\nBB", 1, {"status": "unsolvable"}),
                ("\ufeffAAAA\nBBBB\nCCCC\nDDDD", 0, {"status": "solved", "columns": [2, 4, 1, 3]}),
                ("AB\nBA", 2, None),
            ]:
                board.write_text(layout, encoding="utf-8")
                result = subprocess.run([sys.executable, ROOT / "meowdoku.py", "solve", board],
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
                if expected:
                    self.assertEqual(json.loads(result.stdout), expected)
                else:
                    self.assertIn("disconnected", result.stderr)

    def test_session_round_trip(self):
        rows = read_board(ROOT / "puzzles/generated-5.txt")
        session = AgentSession(rows, "blind")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "session.jsonl"
            with path.open("w", encoding="utf-8") as log:
                for row, col in enumerate(BOARDS["generated-5"], 1):
                    request = {"tool": "place", "cell": [row, col]}
                    print(json.dumps({"request": request, "response": session.call(request)}), file=log)
            replayed, turns = replay_session(rows, path, "blind")
            self.assertEqual(turns, 5)
            self.assertTrue(replayed.solved())

    def test_exact_counter_distinguishes_multiple_and_impossible(self):
        self.assertEqual(count_solutions(["AA", "BB"]), 0)
        self.assertEqual(count_solutions(["AAAA", "BBBB", "CCCC", "DDDD"]), 2)
        with self.assertRaises(ValueError):
            validate_layout(["AB", "BA"])

    def test_replay_proves_only_current_actions(self):
        rows = read_board(ROOT / "puzzles" / "generated-8.txt")
        state = State(rows)
        _, proof = run_logic(rows)
        for action in proof:
            state.apply(action)
        self.assertEqual([c for _, c in state.candidates()["cats"]], BOARDS["generated-8"])
        with self.assertRaises(ValueError):
            state.apply(proof[0])
        fresh = State(rows)
        with self.assertRaises(ValueError):
            fresh.apply({**proof[0], "place": [4, 1]})
        self.assertEqual(fresh.candidates(), State(rows).candidates())

    def test_blind_session_limits_feedback(self):
        rows = read_board(ROOT / "puzzles" / "generated-5.txt")
        session = AgentSession(rows, "blind")
        view = session.call({"tool": "observe"})
        self.assertEqual(view["rows"], rows)
        self.assertEqual(view["cats"], [])
        for tool in ("deduce", "apply", "count", "logic"):
            with self.assertRaises(ValueError):
                session.call({"tool": tool})
        self.assertFalse(session.call({"tool": "submit", "columns": [1] * 5})["valid"])
        with self.assertRaises(ValueError):
            session.call({"tool": "submit", "columns": BOARDS["generated-5"]})

    def test_moves_feedback_and_undo(self):
        rows = read_board(ROOT / "puzzles" / "generated-5.txt")
        session = AgentSession(rows, "blind")
        before = session.call({"tool": "observe"})
        session.call({"tool": "place", "cell": [5, 5]})
        turn = session.call({"tool": "place", "cell": [3, 1]})
        self.assertEqual(turn["changed"]["R4"], [[4, 3]])
        self.assertNotIn("singles", turn)
        with self.assertRaises(ValueError):
            session.call({"tool": "mark", "cells": [[4, 3]]})
        for _ in range(2):
            session.call({"tool": "undo"})
        self.assertEqual(session.call({"tool": "observe"}), before)


if __name__ == "__main__":
    unittest.main()
