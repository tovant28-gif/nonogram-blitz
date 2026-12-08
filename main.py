#!/usr/bin/env python3
"""Nonogram Blitz solver.

Reads one puzzle from /input/<id>.in and writes the solved grid to
/output/<id>.out.  Pure standard library, no network.

Method (written from scratch for this bounty): every line is solved with a
bit-parallel NFA simulation.  The states of a line's clue are laid out in
path order -- gap, run cells, gap, run cells, ..., gap -- so the '#' step is
a single left shift of the state set and the '.' step is a mask with the
gap states.  A forward pass and a backward pass give, for every cell,
whether it can be filled and whether it can be empty in some placement
consistent with the cells already known; cells that can only be one way
are forced.  Rows and columns are propagated to a fixed point (every
puzzle in this bounty is line-solvable, so this finishes the grid); a
small depth-first search over single cells is kept only as a safety net
for puzzles that are not line-solvable.
"""

import os
import sys

sys.setrecursionlimit(10000)


def _line_data(clue):
    """NFA layout for one clue.

    Returns (path_mask, gap_mask, complete_mask, accept_mask):
      path_mask     -- bits of every state, in path order
      gap_mask      -- bits of the gap states only
      complete_mask -- bits of the "run just completed" states: the next
                       cell must be '.' before another '#' may start
      accept_mask   -- the accepting states after the last cell: the
                       trailing gap, or the last run completed exactly
                       at the line's end
    States in path order: the leading gap, then for each run its
    interior cells (length minus one), a "run just completed" state,
    and the following gap state.  With this layout the '#' step is a
    left shift (except out of a completed run, where it is dead) and
    the '.' step keeps gap states in place and moves a completed run
    into its following gap.
    """
    pos = 0
    path = 0
    gaps = 0
    complete = 0
    gaps |= 1 << pos
    path |= 1 << pos
    pos += 1
    for run in clue:
        for _ in range(run - 1):
            path |= 1 << pos
            pos += 1
        complete |= 1 << pos
        path |= 1 << pos
        pos += 1
        gaps |= 1 << pos
        path |= 1 << pos
        pos += 1
    accept = 1 << (pos - 1)
    if clue:
        accept |= 1 << (pos - 2)
    return path, gaps, complete, accept


def _solve_line(path, gaps, complete, accept, n, filled, empty):
    """Complete line logic for one line.

    `filled` / `empty` are bit masks (bit p = cell p) of what is known.
    Returns (new_filled, new_empty): masks of cells forced filled /
    forced empty among the still-unknown cells, or None when no
    placement of the clue is consistent with the known cells.
    """
    # Forward pass: fw[p] = states reachable before cell p.
    fw = [0] * (n + 1)
    s = 1
    fw[0] = 1
    f = filled
    e = empty
    for p in range(n):
        if f & 1:
            s = ((s << 1) & path) & ~((s & complete) << 1)
        elif e & 1:
            s = (s & gaps) | ((s & complete) << 1)
        else:
            sh = (s << 1) & path
            cc = (s & complete) << 1
            s = (sh & ~cc) | ((s & gaps) | cc)
        fw[p + 1] = s
        f >>= 1
        e >>= 1
    if not (fw[n] & accept):
        return None  # no placement fits the known cells

    # Backward pass: t holds bw[p + 1], the states from which cells
    # [p + 1, n) can complete.  Each still-unknown cell is checked
    # here, while fw[p] and bw[p + 1] are both in hand.
    new_filled = 0
    new_empty = 0
    known = filled | empty
    t = accept
    bit = 1 << (n - 1)
    for p in range(n - 1, -1, -1):
        if not (known & bit):
            fs = fw[p]
            sh = (fs << 1) & path
            cc = (fs & complete) << 1
            if ((fs & gaps) | cc) & t:
                # The cell can be empty; forced empty only if it
                # cannot be filled in any consistent placement.
                if ((sh & ~cc) & t) == 0:
                    new_empty |= bit
            else:
                # The cell cannot be empty in any consistent
                # placement, so it must be filled (a placement
                # exists, so it can be).
                new_filled |= bit
        if filled & bit:
            t = ((t >> 1) & path) & ~complete
        elif empty & bit:
            t = (t & gaps) | ((t >> 1) & complete)
        else:
            tr = t >> 1
            t = ((tr & path) & ~complete) | ((t & gaps) | (tr & complete))
        bit >>= 1
    return new_filled, new_empty


class _Board:
    def __init__(self, n, row_clues, col_clues):
        self.n = n
        self.full = (1 << n) - 1
        cache = {}
        for clue in row_clues:
            if clue not in cache:
                cache[clue] = _line_data(clue)
        for clue in col_clues:
            if clue not in cache:
                cache[clue] = _line_data(clue)
        self.row_data = [cache[c] for c in row_clues]
        self.col_data = [cache[c] for c in col_clues]
        self.row_f = [0] * n
        self.row_e = [0] * n
        self.col_f = [0] * n
        self.col_e = [0] * n

    def copy(self):
        b = _Board.__new__(_Board)
        b.n = self.n
        b.full = self.full
        b.row_data = self.row_data
        b.col_data = self.col_data
        b.row_f = self.row_f[:]
        b.row_e = self.row_e[:]
        b.col_f = self.col_f[:]
        b.col_e = self.col_e[:]
        return b

    def solved(self):
        full = self.full
        for r in range(self.n):
            if (self.row_f[r] | self.row_e[r]) != full:
                return False
        return True

    def propagate(self, dirty_r, dirty_c):
        """Run line propagation until no dirty line changes anything.

        dirty_r / dirty_c are bytearrays marking lines to (re)solve.
        Returns False when a line is infeasible.
        """
        n = self.n
        row_f = self.row_f
        row_e = self.row_e
        col_f = self.col_f
        col_e = self.col_e
        while True:
            changed = False
            for r in range(n):
                if not dirty_r[r]:
                    continue
                dirty_r[r] = 0
                if (row_f[r] | row_e[r]) == self.full:
                    continue
                path, gaps, complete, accept = self.row_data[r]
                res = _solve_line(path, gaps, complete, accept, n, row_f[r], row_e[r])
                if res is None:
                    return False
                nf, ne = res
                if nf:
                    row_f[r] |= nf
                    m = nf
                    while m:
                        low = m & -m
                        c = low.bit_length() - 1
                        m ^= low
                        col_f[c] |= 1 << r
                        dirty_c[c] = 1
                    changed = True
                if ne:
                    row_e[r] |= ne
                    m = ne
                    while m:
                        low = m & -m
                        c = low.bit_length() - 1
                        m ^= low
                        col_e[c] |= 1 << r
                        dirty_c[c] = 1
                    changed = True
            for c in range(n):
                if not dirty_c[c]:
                    continue
                dirty_c[c] = 0
                if (col_f[c] | col_e[c]) == self.full:
                    continue
                path, gaps, complete, accept = self.col_data[c]
                res = _solve_line(path, gaps, complete, accept, n, col_f[c], col_e[c])
                if res is None:
                    return False
                nf, ne = res
                if nf:
                    col_f[c] |= nf
                    m = nf
                    while m:
                        low = m & -m
                        r = low.bit_length() - 1
                        m ^= low
                        row_f[r] |= 1 << c
                        dirty_r[r] = 1
                    changed = True
                if ne:
                    col_e[c] |= ne
                    m = ne
                    while m:
                        low = m & -m
                        r = low.bit_length() - 1
                        m ^= low
                        row_e[r] |= 1 << c
                        dirty_r[r] = 1
                    changed = True
            if not changed:
                return True

    def guess(self):
        """Depth-first search fallback (safety net only)."""
        n = self.n
        for r in range(n):
            unk = self.full & ~(self.row_f[r] | self.row_e[r])
            if unk:
                low = unk & -unk
                c = low.bit_length() - 1
                break
        else:
            return self
        for filled in (True, False):
            b = self.copy()
            dirty_r = bytearray(n)
            dirty_c = bytearray(n)
            if filled:
                b.row_f[r] |= low
                b.col_f[c] |= 1 << r
            else:
                b.row_e[r] |= low
                b.col_e[c] |= 1 << r
            dirty_r[r] = 1
            dirty_c[c] = 1
            if b.propagate(dirty_r, dirty_c):
                got = b.guess()
                if got is not None:
                    return got
        return None


def solve_puzzle(n, row_clues, col_clues):
    board = _Board(n, row_clues, col_clues)
    dirty_r = bytearray(b"\x01" * n)
    dirty_c = bytearray(b"\x01" * n)
    if board.propagate(dirty_r, dirty_c) and board.solved():
        return board.row_f
    got = board.guess()
    if got is not None:
        return got.row_f
    # Unreachable for a well-posed puzzle; emit the forced cells and
    # '.' elsewhere rather than crashing.
    return board.row_f


def parse(text):
    lines = text.split("\n")
    # Drop a trailing empty piece from a final newline, keep the rest.
    while lines and lines[-1] == "":
        lines.pop()
    n = int(lines[0].strip())
    clues = []
    for i in range(1, 2 * n + 1):
        line = lines[i].strip() if i < len(lines) else ""
        if line == "":
            clues.append(())
        else:
            clues.append(tuple(int(x) for x in line.split()))
    return n, clues[:n], clues[n:]


def main():
    in_dir = "/input"
    out_dir = "/output"
    names = sorted(os.listdir(in_dir))
    name = None
    for cand in names:
        if cand.endswith(".in"):
            name = cand
            break
    if name is None:
        name = names[0]
    with open(os.path.join(in_dir, name), "r", encoding="utf-8") as fh:
        text = fh.read()
    n, row_clues, col_clues = parse(text)
    row_f = solve_puzzle(n, row_clues, col_clues)
    out_lines = []
    for r in range(n):
        bits = row_f[r]
        out_lines.append("".join("#" if (bits >> c) & 1 else "." for c in range(n)))
    stem = name[:-3] if name.endswith(".in") else name
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, stem + ".out"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out_lines) + "\n")


if __name__ == "__main__":
    main()
