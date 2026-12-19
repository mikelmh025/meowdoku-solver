"""Local deductions for Meowdoku. Coordinates and line numbers start at one."""

from itertools import combinations

from factory import validate_layout


def _coordinates(cells):
    return [list(cell) for cell in sorted(cells)]


def _is_coordinate(value):
    return (isinstance(value, (list, tuple)) and len(value) == 2
            and all(type(index) is int for index in value))


class State:
    """Candidates still include confirmed cats, so a filled unit shows its cat."""

    rules = ("single", "lock", "common", "hall")

    def __init__(self, rows, givens=()):
        validate_layout(rows)
        self.rows = tuple(rows)
        self._groups = {}
        self._membership = {}
        for r, row in enumerate(rows, 1):
            for c, color in enumerate(row, 1):
                cell = (r, c)
                units = (f"R{r}", f"C{c}", f"@{color}")
                self._membership[cell] = units
                for unit in units:
                    self._groups.setdefault(unit, set()).add(cell)
        self._possible = set(self._membership)
        self._cats = set()
        self._filled = set()
        for cell in givens:
            if not _is_coordinate(cell):
                raise ValueError("A given must be an integer row and column")
            self._place(tuple(cell))

    def _conflict(self, a, b):
        if a == b:
            return False
        r, c = a
        s, d = b
        return (r == s or c == d or self.rows[r - 1][c - 1] == self.rows[s - 1][d - 1]
                or (abs(r - s) == 1 and abs(c - d) == 1))

    def _place(self, cell, *, allow_contradiction=False):
        if cell in self._cats or cell not in self._possible:
            raise ValueError(f"Cell {cell} is already filled, blocked, or off-board")
        possible = {other for other in self._possible if not self._conflict(cell, other)}
        return self._commit(possible, cell, allow_contradiction=allow_contradiction)

    def _commit(self, possible, cat=None, *, allow_contradiction=False):
        filled = self._filled if cat is None else self._filled.union(self._membership[cat])
        for unit, members in self._groups.items():
            if not allow_contradiction and unit not in filled and members.isdisjoint(possible):
                raise ValueError(f"Move leaves {unit} without any candidates")
        before = self.candidates()
        self._possible = possible
        self._filled = filled
        if cat is not None:
            self._cats.add(cat)
        return self.delta(before)

    def mark(self, cells, *, allow_contradiction=False):
        """Cross out agent-selected squares together. Repeated marks are harmless.

        This checks coordinates, placed cats and empty units. The caller supplies
        the reasoning that the marks preserve a solution.
        """
        if not isinstance(cells, (list, tuple)) or not cells:
            raise ValueError("Supply a nonempty list of cells")
        if not all(_is_coordinate(cell) for cell in cells):
            raise ValueError("Each cell needs an integer row and column")
        marked = {tuple(cell) for cell in cells}
        if not marked <= self._membership.keys() or marked & self._cats:
            raise ValueError("A mark is off-board or contains a placed cat")
        return self._commit(self._possible - marked, allow_contradiction=allow_contradiction)

    def place(self, cell):
        """Place an agent-selected cat, propagate its direct conflicts, and return the delta."""
        if not _is_coordinate(cell):
            raise ValueError("A cell needs an integer row and column")
        return self._place(tuple(cell))

    def _cells(self, unit):
        return self._groups[unit] & self._possible

    def candidates(self):
        """Read-only JSON view. R1, C1, and @A mean row 1, column 1, and region A."""
        return {"units": {u: _coordinates(self._cells(u)) for u in self._groups},
                "cats": _coordinates(self._cats)}

    def delta(self, before_view):
        """Changes since a candidates() snapshot, including units reopened by undo."""
        after = self.candidates()
        previously_filled = {u for cell in before_view["cats"] for u in self._membership[tuple(cell)]}
        changed = {u: cells for u, cells in after["units"].items() if u not in self._filled
                   and (cells != before_view["units"][u] or u in previously_filled)}
        return {"cats": after["cats"], "changed": changed,
                "singles": {u: cells[0] for u, cells in changed.items() if len(cells) == 1},
                "solved": self.solved()}

    def contradictions(self):
        """Unfilled units with no candidates. Deeper infeasibility can go undetected."""
        return [u for u in self._groups if u not in self._filled and not self._cells(u)]

    def solved(self):
        return len(self._cats) == len(self.rows)

    def _locks(self, rule, units, cells):
        # Each source needs a distinct cat. If k sources can only use k target
        # units in another family, those targets have no capacity left outside.
        actions = []
        for index in range(3):
            targets = {self._membership[cell][index] for cell in cells}
            if len(targets) != len(units) or next(iter(targets))[0] == units[0][0]:
                continue
            covered = set().union(*(self._cells(u) for u in targets))
            remove = covered - cells
            if remove:
                actions.append({"rule": rule, "units": list(units), "targets": sorted(targets),
                                "remove": _coordinates(remove)})
        return actions

    def deduce(self, rule, units):
        """Check exactly the agent's chosen rule and its named source units.

        A single, lock or common conflict takes one source. A Hall deduction
        takes two or more distinct sources from the same family. A lock is the
        one-source version. An unproductive choice returns an empty list.
        """
        if rule not in self.rules:
            raise ValueError(f"Unknown rule {rule!r}")
        if not isinstance(units, (tuple, list)) or not units:
            raise ValueError("Supply a nonempty list of source unit IDs")
        if any(not isinstance(u, str) or u not in self._groups for u in units):
            raise ValueError("Unknown source unit")
        if len(set(units)) != len(units) or len({u[0] for u in units}) != 1:
            raise ValueError("Use distinct source units from one family")
        if (len(units) > 1) != (rule == "hall"):
            raise ValueError("Hall takes multiple sources, other rules take a single source")
        if any(u in self._filled for u in units):
            return []
        groups = [self._cells(u) for u in units]
        if not all(groups):
            return []
        cells = set.union(*groups)
        if rule in ("lock", "hall"):
            return self._locks(rule, units, cells)
        if rule == "single":
            if len(cells) == 1:
                return [{"rule": rule, "units": list(units), "place": list(next(iter(cells)))}]
            return []

        # Putting a cat on any of these cells would wipe out the entire source.
        remove = {x for x in self._possible - cells
                  if all(self._conflict(x, source) for source in cells)}
        if remove:
            return [{"rule": rule, "units": list(units), "remove": _coordinates(remove)}]
        return []

    def propose(self, rule=None, units=None):
        """Scan the first productive rule family; give a rule and units for a targeted check.

        Automatic Hall scans cover pairs and triples. deduce() accepts larger
        explicit subsets. Apply one action and then refresh the candidate view.
        """
        if units is not None:
            return self.deduce(rule, units)
        if rule is not None and rule not in self.rules:
            raise ValueError(f"Unknown rule {rule!r}")
        if self.contradictions():
            return []
        active = [u for u in self._groups if u not in self._filled]
        for name in self.rules if rule is None else (rule,):
            if name == "hall":
                sources = (subset for family in ("R", "C", "@") for k in (2, 3)
                           for subset in combinations([u for u in active if u[0] == family], k))
            else:
                sources = ([u] for u in active)
            actions = [a for group in sources for a in self.deduce(name, group)]
            if actions:
                return actions
        return []

    def apply(self, action, *, allow_contradiction=False):
        """Re-derive the supplied proof on the current state before mutating it.

        An agent may submit a complete deduction or a nonempty subset of its
        eliminations. A stale or unsupported move raises ValueError atomically.
        Proof replay may record a derived empty unit as a terminal contradiction.
        """
        if self.contradictions():
            raise ValueError("No proof actions are possible after a contradiction")
        if not isinstance(action, dict):
            raise ValueError("A proof action must be an object")
        rule, units = action.get("rule"), action.get("units")
        proofs = self.deduce(rule, units)
        for proof in proofs:
            if set(action) != set(proof):
                continue
            if rule == "single":
                if _is_coordinate(action["place"]) and action["place"] == proof["place"]:
                    self._place(tuple(proof["place"]), allow_contradiction=allow_contradiction)
                    return
                continue
            remove = action["remove"]
            if (action.get("targets") != proof.get("targets") or not isinstance(remove, list)
                    or not remove
                    or not all(_is_coordinate(cell) and cell in proof["remove"] for cell in remove)):
                continue
            self.mark(remove, allow_contradiction=allow_contradiction)
            return
        raise ValueError("This action is stale or its source units do not prove it")
