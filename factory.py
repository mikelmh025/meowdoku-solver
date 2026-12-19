"""Connected Meowdoku maps, candidate checking and independent uniqueness checks.

Rows are strings of single-character region labels. Candidate columns are
one-based, ordered from the top row down. No external dependencies.
"""
import random
import string
from itertools import islice


def _neighbors(cell, size):
    row, column = cell
    for r, c in ((row - 1, column), (row + 1, column),
                 (row, column - 1), (row, column + 1)):
        if 0 <= r < size and 0 <= c < size:
            yield r, c


def validate_layout(rows):
    """Raise ValueError for a malformed layout, or return True."""
    if isinstance(rows, (str, bytes)) or not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError("Pass a nonempty list or tuple of row strings.")
    size = len(rows)
    if any(not isinstance(row, str) or len(row) != size for row in rows):
        raise ValueError("The map must be square.")
    labels = set("".join(rows))
    if len(labels) != size or any(label.isspace() for label in labels):
        raise ValueError(f"A {size}x{size} map needs exactly {size} distinct non-whitespace labels.")
    visited = set()
    seen_labels = set()
    for r, row in enumerate(rows):
        for c, label in enumerate(row):
            if (r, c) in visited:
                continue
            if label in seen_labels:
                raise ValueError(f"Region {label!r} is disconnected.")
            seen_labels.add(label)
            frontier = [(r, c)]
            visited.add((r, c))
            while frontier:
                for neighbor in _neighbors(frontier.pop(), size):
                    nr, nc = neighbor
                    if neighbor not in visited and rows[nr][nc] == label:
                        visited.add(neighbor)
                        frontier.append(neighbor)
    return True


def verify(rows, columns):
    """Check a completion directly. Invalid maps raise ValueError."""
    validate_layout(rows)
    size = len(rows)
    try:
        columns = tuple(columns)
    except TypeError:
        return False
    if len(columns) != size or any(type(c) is not int or not 1 <= c <= size for c in columns):
        return False
    return (len(set(columns)) == size
            and len({rows[r][c - 1] for r, c in enumerate(columns)}) == size
            and all(abs(a - b) > 1 for a, b in zip(columns, columns[1:])))


def solve(rows):
    """Return the first completion as one-based columns, or None if impossible."""
    validate_layout(rows)
    return next(_solutions(rows), None)


def count_solutions(rows, limit=2):
    """Return min(number of completions, limit) by independent row enumeration."""
    validate_layout(rows)
    if type(limit) is not int or limit < 1:
        raise ValueError("The solution count limit must be a positive integer.")
    return sum(1 for _ in islice(_solutions(rows), limit))


def _solutions(rows):
    """Enumerate completions of a validated map, pruning conflicts by bit mask."""
    size = len(rows)
    bits = {label: 1 << i for i, label in enumerate(sorted(set("".join(rows))))}
    region_bits = [[bits[label] for label in row] for row in rows]
    all_columns = (1 << size) - 1

    columns = [0] * size

    def visit(row, used_columns, used_regions, previous):
        if row == size:
            yield columns.copy()
            return
        available = all_columns & ~(used_columns | (previous << 1) | (previous >> 1))
        while available:
            column = available & -available
            available ^= column
            region = region_bits[row][column.bit_length() - 1]
            if not used_regions & region:
                columns[row] = column.bit_length()
                yield from visit(row + 1, used_columns | column, used_regions | region, column)

    yield from visit(0, 0, 0, 0)


def _random_layout(size, rng, fixed_regions=0):
    placement = list(range(size))
    while True:
        rng.shuffle(placement)
        if all(abs(a - b) > 1 for a, b in zip(placement, placement[1:])):
            break
    labels = list(string.ascii_uppercase[:size])
    rng.shuffle(labels)
    board = [[""] * size for _ in range(size)]
    frontiers = [[] for _ in labels]
    fixed = set(rng.sample(range(size), fixed_regions))
    for r, c in enumerate(placement):
        board[r][c] = labels[r]
        if r not in fixed:
            frontiers[r].extend(_neighbors((r, c), size))
    # Variable growth speeds produce compact regions alongside long or tiny ones.
    speeds = [rng.uniform(0.1, 1.0) ** 2 for _ in labels]
    while any(frontiers):
        weights = [speed if frontier else 0 for speed, frontier in zip(speeds, frontiers)]
        i = rng.choices(range(size), weights=weights)[0]
        frontier = frontiers[i]
        j = rng.randrange(len(frontier))
        frontier[j], frontier[-1] = frontier[-1], frontier[j]
        r, c = frontier.pop()
        if board[r][c]:
            continue
        board[r][c] = labels[i]
        frontiers[i].extend((nr, nc) for nr, nc in _neighbors((r, c), size)
                            if not board[nr][nc])
    return ["".join(row) for row in board]


def generate(size, seed):
    """Return a reproducible, uniquely solvable map for size 4 through 10."""
    if type(size) is not int or not 4 <= size <= 10:
        raise ValueError("Choose a board size from 4 through 10.")
    if type(seed) is not int:
        raise ValueError("Use an integer seed.")
    rng = random.Random(seed)
    # Try unrestricted shapes first. If necessary, pin more seeds as
    # singleton regions. With N-1 pinned, the remaining row fixes the last
    # cat, and the remaining cells stay connected around the isolated seeds.
    for fixed_regions in range(size):
        attempts = 64 if fixed_regions == 0 else 8
        for _ in range(attempts):
            rows = _random_layout(size, rng, fixed_regions)
            if count_solutions(rows) == 1:
                return rows
    raise AssertionError("The singleton fallback must have exactly one completion.")
