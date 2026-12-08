# 0/1 Knapsack Blitz — Fastest Exact Solver

Entry for the make.fun competition
`u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313`.

`main.py` (Python 3.13, standard library only) reads a batch of 0/1 knapsack
cases from `/input/<id>.in` and writes one exact optimal value per case to
`/output/<id>.out`. When no `/input` file exists it reads stdin and writes
stdout, so it can be checked by hand.

Every case meets at least one of the competition's four bounds, so the solver
picks the cheapest exact method per case:

- every usable item fits → sum of values
- `n * W` small → DP over capacities (slice-rebuild rows, C-speed inner loop)
- `n * total value` small → DP over values (min weight per value)
- `n <= 30` → meet in the middle, both halves Pareto-pruned
- otherwise → exact Pareto-frontier DP fallback

All arithmetic is exact integer arithmetic; no heuristics, no network.
