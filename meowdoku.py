"""Meowdoku command line and line-delimited JSON agent tools."""

import argparse
import json
import sys
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path

from factory import count_solutions, generate, solve, validate_layout, verify
from helper import State


def read_board(path):
    rows = Path(path).read_text(encoding="utf-8-sig").splitlines()
    validate_layout(rows)
    return rows


def summarize(state):
    cats = state.candidates()["cats"]
    if state.solved():
        status = "solved"
    elif state.contradictions():
        status = "contradiction"
    else:
        status = "stuck"
    return {"status": status, "cats": cats}


def run_logic(rows):
    state = State(rows)
    trace = []
    while not state.solved():
        choices = state.propose()
        if not choices:
            break
        action = choices[0]
        state.apply(action, allow_contradiction=True)
        trace.append(action)
    return state, trace


class AgentSession:
    """A mutable board. Placement and proof steps report newly changed units."""

    def __init__(self, rows, mode):
        self.rows = rows
        self.mode = mode
        self.state = State(rows)
        self.history = []
        self.finished = False

    def _feedback(self, delta):
        if self.mode == "blind":
            delta.pop("singles", None)
        result = {"accepted": True, **delta}
        if self.state.solved():
            columns = [c for _, c in self.state.candidates()["cats"]]
            result.update(valid=verify(self.rows, columns), columns=columns)
        return result

    def call(self, request):
        if self.finished:
            raise ValueError("The run has ended")
        if not isinstance(request, dict):
            raise ValueError("Send one JSON object per line")
        tool = request.get("tool")
        if tool == "observe":
            return {"rows": self.rows, **self.state.candidates()}
        if tool == "undo":
            if not self.history:
                raise ValueError("No move to undo")
            before = self.state.candidates()
            self.state = self.history.pop()
            return self._feedback(self.state.delta(before))
        if tool == "submit":
            columns = request.get("columns")
            if not isinstance(columns, list):
                raise ValueError("Supply columns as a JSON array")
            self.finished = True
            valid = verify(self.rows, columns)
            if valid:
                units = self.state.candidates()["units"]
                valid = all([r, c] in units[f"R{r}"] for r, c in enumerate(columns, 1))
            if valid:
                existing = {tuple(cat) for cat in self.state.candidates()["cats"]}
                for r, c in enumerate(columns, 1):
                    if (r, c) not in existing:
                        self.state.place([r, c])
            return {"valid": valid, "finished": True}
        if self.mode == "blind":
            if tool not in ("mark", "place"):
                raise ValueError("Blind tools: observe, mark, place, undo, submit")
            previous = deepcopy(self.state)
            if tool == "mark":
                delta = self.state.mark(request.get("cells"))
            else:
                delta = self.state.place(request.get("cell"))
            self.history.append(previous)
            return self._feedback(delta)
        if tool == "deduce":
            return {"actions": self.state.deduce(request.get("rule"), request.get("units"))}
        if tool == "apply":
            previous = deepcopy(self.state)
            self.state.apply(request.get("action"))
            self.history.append(previous)
            return self._feedback(self.state.delta(previous.candidates()))
        raise ValueError("Assisted tools: observe, deduce, apply, undo, submit")


def dispatch(session, request):
    try:
        return session.call(request)
    except ValueError as exc:
        return {"error": str(exc)}


def serve(rows, mode, record=None):
    session = AgentSession(rows, mode)
    with (open(record, "x", encoding="utf-8") if record else nullcontext()) as log:
        for line in sys.stdin:
            try:
                request = json.loads(line)
            except ValueError as exc:
                print(json.dumps({"error": str(exc)}), flush=True)
                continue
            response = dispatch(session, request)
            if log:
                print(json.dumps({"request": request, "response": response}), file=log, flush=True)
            print(json.dumps(response), flush=True)
            if session.finished:
                return 0 if response["valid"] else 1
    return 0


def same_json(a, b):
    """Compare recorded JSON without treating true, 1 and 1.0 as identical."""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def replay_proof(rows, path):
    """Re-derive every move from a raw action array or the output of logic --trace."""
    proof = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    trace = proof.get("trace") if isinstance(proof, dict) else proof
    if not isinstance(trace, list):
        raise ValueError("Expected a JSON action array or an object with a trace array")

    state = State(rows)
    for index, action in enumerate(trace, 1):
        try:
            state.apply(action, allow_contradiction=True)
        except ValueError as exc:
            raise ValueError(f"Proof action {index}: {exc}") from exc

    if isinstance(proof, dict):
        expected = {**summarize(state), "steps": len(trace)}
        for key, value in expected.items():
            if key in proof and not same_json(proof[key], value):
                raise ValueError(f"Proof {key} differs from the replayed result")
    return state, trace


def replay_session(rows, path, mode):
    session = AgentSession(rows, mode)
    turns = 0
    with open(path, encoding="utf-8-sig") as saved:
        for turns, line in enumerate(saved, 1):
            if session.finished:
                raise ValueError(f"Unexpected turn {turns} after final submission")
            turn = json.loads(line)
            if not isinstance(turn, dict) or "request" not in turn or "response" not in turn:
                raise ValueError(f"Missing request or response on turn {turns}")
            response = dispatch(session, turn["request"])
            if not same_json(response, turn["response"]):
                raise ValueError(f"Recorded and replayed responses differ on turn {turns}")
            if response.get("finished") and not response.get("valid"):
                raise ValueError(f"The run ended with an invalid submission on turn {turns}")
    return session.state, turns


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    find = commands.add_parser("solve", help="find one valid completion by exact search")
    find.add_argument("board")
    create = commands.add_parser("generate", help="print a fresh, unique connected map")
    create.add_argument("size", type=int)
    create.add_argument("--seed", type=int, required=True)
    check = commands.add_parser("verify", help="check one proposed column per row")
    check.add_argument("board")
    check.add_argument("columns", type=int, nargs="+")
    count = commands.add_parser("count", help="classify a board as unsolvable, unique, or multiple")
    count.add_argument("board")
    logic = commands.add_parser("logic", help="run the deterministic deduction baseline")
    logic.add_argument("board")
    logic.add_argument("--trace", action="store_true", help="include actions for JSON replay")
    replay = commands.add_parser("replay", help="validate a proof (.json) or a session transcript (.jsonl)")
    replay.add_argument("board")
    replay.add_argument("proof")
    replay.add_argument("--mode", choices=("blind", "assisted"), default="blind", help="session transcript mode")
    agent = commands.add_parser("session", help="read one agent tool request per line on stdin")
    agent.add_argument("board")
    agent.add_argument("--mode", choices=("blind", "assisted"), default="blind")
    agent.add_argument("--record", metavar="FILE.jsonl", help="create a new file of requests and responses")
    args = parser.parse_args()
    try:
        if args.command == "generate":
            print("\n".join(generate(args.size, args.seed)))
            return 0
        rows = read_board(args.board)
        if args.command == "solve":
            columns = solve(rows)
            if columns is None:
                print(json.dumps({"status": "unsolvable"}))
                return 1
            print(json.dumps({"status": "solved", "columns": columns}))
            return 0
        if args.command == "session":
            return serve(rows, args.mode, args.record)
        if args.command == "verify":
            valid = verify(rows, args.columns)
            print(json.dumps({"valid": valid}))
            return 0 if valid else 1
        if args.command == "count":
            n = count_solutions(rows, 2)
            print(json.dumps({"multiplicity": ["none", "unique", "multiple"][n]}))
            return 0
        if args.command == "replay":
            if Path(args.proof).suffix.lower() == ".jsonl":
                state, turns = replay_session(rows, args.proof, args.mode)
                result = summarize(state)
                if result["status"] == "stuck":
                    result["status"] = "partial"
                print(json.dumps({**result, "turns": turns}))
                return 0 if state.solved() else 1
            state, trace = replay_proof(rows, args.proof)
        else:
            state, trace = run_logic(rows)
        result = {**summarize(state), "steps": len(trace)}
        if args.command == "replay" and result["status"] == "stuck":
            result["status"] = "partial"
        if args.command == "logic" and args.trace:
            result["trace"] = trace
        print(json.dumps(result))
        return 0 if state.solved() else 1
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
