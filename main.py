#!/usr/bin/env python3
"""Exact 0/1 knapsack solver for the make.fun Knapsack Blitz bounty.

Reads a batch of cases from the input mount (/input/<id>.in in a container,
or the directory MAKEFUN_INPUT_DIR names on the process driver) and writes
one answer per case to the output mount (/output/<id>.out). Falls back to
stdin/stdout when no input file exists, so the program can be checked by
hand.

Every case in the hidden tests meets at least one of four bounds, so the
solver picks, case by case, the cheapest exact method for that case:

  * every usable item fits          -> the answer is the sum of values
  * n * W small                      -> DP over capacities
  * n * total value small            -> DP over values (min weight per value)
  * n <= 30                          -> meet in the middle
  * otherwise                        -> exact Pareto-frontier DP (fallback)

The two array DPs use a slice assignment whose right-hand side is a list
comprehension: the whole row is rebuilt from the previous row in one pass,
which keeps the inner loop in fast C-level iteration instead of a Python
for loop over every cell. All arithmetic is exact integer arithmetic.
"""

import bisect
import os
import sys

INF = float("inf")


def dp_capacity(items, W):
    """Max value with capacity W; items are (weight, value) pairs.

    dp[c] is the best value achievable with capacity exactly c (or less).
    One slice rebuild per item: new[c] = max(old[c], old[c - w] + v).
    """
    dp = [0] * (W + 1)
    for w, v in items:
        if w > W:
            continue
        dp[w:] = [a if a > b + v else b + v for a, b in zip(dp[w:], dp)]
    return dp[W]


def dp_values(items, W, total_value):
    """Max value with capacity W, via min weight per value.

    dp[x] is the smallest weight achieving value exactly x. One slice
    rebuild per item, over the values reachable so far only.
    """
    dp = [INF] * (total_value + 1)
    dp[0] = 0
    cur = 0
    for w, v in items:
        new_hi = cur + v
        dp[v:new_hi + 1] = [
            a if a < b + w else b + w for a, b in zip(dp[v:new_hi + 1], dp[:cur + 1])
        ]
        cur = new_hi
    for ans in range(cur, -1, -1):
        if dp[ans] <= W:
            return ans
    return 0


def meet_in_middle(items, W):
    """Exact meet in the middle for n <= 30."""
    n = len(items)
    half = n // 2
    left = items[:half]
    right = items[half:]

    def subsets(part):
        res = [(0, 0)]
        for w, v in part:
            res += [(w0 + w, v0 + v) for w0, v0 in res if w0 + w <= W]
        return res

    right_subs = subsets(right)
    right_subs.sort()
    rw = []
    rv = []
    best = -1
    for w0, v0 in right_subs:
        if v0 > best:
            rw.append(w0)
            rv.append(v0)
            best = v0
    # Prune the left half the same way: a left subset dominated on both
    # axes by another left subset can never win against any right subset.
    left_subs = subsets(left)
    left_subs.sort()
    pruned_left = []
    best = -1
    for w0, v0 in left_subs:
        if v0 > best:
            pruned_left.append((w0, v0))
            best = v0
    ans = 0
    for w0, v0 in pruned_left:
        i = bisect.bisect_right(rw, W - w0) - 1
        if i >= 0:
            total = v0 + rv[i]
            if total > ans:
                ans = total
    return ans


def frontier(items, W):
    """Exact Pareto-frontier DP: keep only (weight, value) pairs no other
    pair beats on both axes. Exact for any case; used only as a fallback
    when no cheaper method applies."""
    front = [(0, 0)]
    for w, v in items:
        cand = [(w0 + w, v0 + v) for w0, v0 in front if w0 + w <= W]
        merged = sorted(front + cand)
        kept = []
        best = -1
        for w0, v0 in merged:
            if v0 > best:
                if kept and kept[-1][0] == w0:
                    kept[-1] = (w0, v0)
                else:
                    kept.append((w0, v0))
                best = v0
        front = kept
    return front[-1][1] if front else 0


def solve_case(items, W):
    """items: list of (weight, value); returns the max achievable value."""
    if W <= 0 or not items:
        return 0
    usable = [(w, v) for w, v in items if w <= W and v > 0]
    if not usable:
        return 0
    n = len(usable)
    total_w = 0
    total_v = 0
    for w, v in usable:
        total_w += w
        total_v += v
    if total_w <= W:
        return total_v
    cost_w = n * W
    cost_v = n * total_v
    cost_m = (1 << (n // 2)) + (1 << (n - n // 2)) if n <= 34 else None
    if cost_m is not None and cost_m <= cost_w and cost_m <= cost_v:
        return meet_in_middle(usable, W)
    if cost_w <= cost_v:
        if W <= 2000000:
            return dp_capacity(usable, W)
        return frontier(usable, W)
    if total_v <= 2000000:
        return dp_values(usable, W, total_v)
    return frontier(usable, W)


def solve_all(nums):
    """nums: flat list of ints; first is T, then T cases. Returns answers."""
    pos = 0
    t = nums[0]
    pos = 1
    answers = []
    for _ in range(t):
        n = nums[pos]
        W = nums[pos + 1]
        pos += 2
        items = []
        for _ in range(n):
            items.append((nums[pos], nums[pos + 1]))
            pos += 2
        answers.append(solve_case(items, W))
    return answers


def main():
    # The harness mounts the case input and the output directory at /input
    # and /output inside a container, and hands the same mounts to the
    # program through MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR on the
    # process driver (where they are host temp directories, not /input and
    # /output). Read the variables first so the program finds its input
    # under every driver; fall back to the container paths.
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    in_files = []
    try:
        in_files = sorted(
            f for f in os.listdir(input_dir) if f.endswith(".in")
        )
    except OSError:
        in_files = []
    if in_files:
        in_path = os.path.join(input_dir, in_files[0])
        with open(in_path, "rb") as fh:
            data = fh.read()
        answers = solve_all(list(map(int, data.split())))
        out_id = in_files[0][:-3] + ".out"
        os.makedirs(output_dir, exist_ok=True)
        with open(os.path.join(output_dir, out_id), "w") as fh:
            fh.write("\n".join(str(a) for a in answers))
            fh.write("\n")
    else:
        data = sys.stdin.buffer.read()
        answers = solve_all(list(map(int, data.split())))
        sys.stdout.write("\n".join(str(a) for a in answers))
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
