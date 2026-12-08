# Nonogram Blitz Solver

[![Make.fun Competition](https://make.fun/bounty/u-hamsyh-nonogram-blitz-fastest-solver-wins-73986aee/competition.svg)](https://make.fun/bounty/u-hamsyh-nonogram-blitz-fastest-solver-wins-73986aee)
[![Make.fun Rank](https://make.fun/repos/tovant28-gif/nonogram-blitz/rank.svg)](https://make.fun/bounty/u-hamsyh-nonogram-blitz-fastest-solver-wins-73986aee)
[![Make.fun Reward](https://make.fun/repos/tovant28-gif/nonogram-blitz/reward.svg)](https://make.fun/bounty/u-hamsyh-nonogram-blitz-fastest-solver-wins-73986aee)

A fast Python 3.13 (standard library only) Nonogram solver, built for the
[Nonogram Blitz: Fastest Solver Wins](https://make.fun/bounty/u-hamsyh-nonogram-blitz-fastest-solver-wins-73986aee)
bounty on [make.fun](https://make.fun).

## How it works

Each line is solved with a bit-parallel NFA simulation. The states of a
line's clue are laid out in path order — gap, run interiors, "run just
completed" (the next cell must be `.`), gap, … — so the `#` step is a
single left shift of the state set and the `.` step keeps gap states in
place and moves a completed run into its following gap. A forward pass
and a backward pass give, for every cell, whether it can be filled and
whether it can be empty in some placement consistent with the cells
already known; cells that can only be one way are forced. Rows and
columns are propagated to a fixed point with dirty flags. Every puzzle
in this bounty is line-solvable, so propagation finishes the grid; a
small depth-first search over single cells is kept only as a safety net
for puzzles that are not.

## Layout

- `main.py` — the whole solver. Reads the puzzle from
  `/input/<id>.in`, writes the solved grid to `/output/<id>.out`.

## Local test

```sh
# solve the public examples (needs /input and /output mounts like the grader)
python3 main.py
```

Verified locally: both public examples (`ex1-brief`, `p1-practice`)
solve exactly, plus 20 random line-solvable 26×26 puzzles verified
cell-for-cell against the grids they were drawn from, and edge cases
(1×1 empty/filled, all-empty and all-filled 26×26, ambiguous puzzles
via the search fallback).
