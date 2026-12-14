"""Exact common one- and two-interval support for the single-gap action."""
import argparse
from itertools import accumulate
import json
from math import comb
from pathlib import Path

import numpy as np

from f10_gap_block_write import costs, observations, verify


def solve(n, constraints, audit=False):
    # Index by decreasing duration, then start, for the best compatible second interval.
    spans = [(i, i+w) for w in range(n, 0, -1) for i in range(n-w+1)]
    size = len(spans)
    allowed = [0]*size
    bits = 0
    starts = [0]*(n+1)
    for j, (a, _) in enumerate(spans):
        starts[a] |= 1 << j
    for i in range(n-1, -1, -1):
        bits |= starts[i]
        starts[i] = bits
    for i, (_, end) in enumerate(spans):
        allowed[i] = starts[end+1] if end < n else 0
    pairs = sum(bin(b).count("1") for b in allowed)
    if pairs != comb(n+1, 4) or size != comb(n+1, 2):
        raise ValueError("pair coverage")
    singles = set(range(size))
    for values, strict in constraints:
        p = list(accumulate(values, initial=0))
        if len(p) != n+1:
            raise ValueError("width")
        v = [p[b]-p[a] for a, b in spans]
        order = sorted(range(size), key=v.__getitem__)
        bits = j = 0
        for i in reversed(order):
            limit = -v[i]-int(strict)
            while j < size and v[order[j]] <= limit:
                bits |= 1 << order[j]
                j += 1
            allowed[i] &= bits
        singles.intersection_update(i for i in order if v[i] <= -int(strict))
    feasible = sum(bin(b).count("1") for b in allowed)
    if audit:
        def ok(parts):
            return all(sum(sum(v[a:b]) for a, b in parts) <= -int(strict)
                       for v, strict in constraints)
        for i, first in enumerate(spans):
            if (i in singles) != ok([first]):
                raise ValueError("single oracle")
            for j, second in enumerate(spans):
                if bool(allowed[i] & (1 << j)) != (first[1] < second[0] and ok([first, second])):
                    raise ValueError("pair oracle")
    best = []
    if singles:
        best = [spans[min(singles)]]
    elif feasible:
        options = ([spans[i], spans[(b & -b).bit_length()-1]] for i, b in enumerate(allowed) if b)
        best = min(options, key=lambda q: (-sum(b-a for a, b in q), q))
    return dict(single=size, pair=pairs, feasible_single=len(singles), feasible_pair=feasible, best=best)


def evaluate(base, candidate, pin, dry_run):
    jobs = [j for j in observations(base, candidate, pin, dry_run) if j[0]["branch"] == "single"]
    if dry_run:
        return dict(targets=8, controls=2)
    if len(jobs) != 10:
        raise ValueError("coverage")
    solve(7, [([1, -1, 0, 2, -3, 1, 1], True), ([-1, 2, 0, 1, -1, 2, -1], False)], True)
    constraints = []
    for job in jobs:
        recovery, weak, _ = costs(job)
        constraints.extend([(recovery[448:640], job[0]["target"]), (weak[448:640], False)])
    solve(9, [(v[:9], strict) for v, strict in constraints], True)
    result = solve(192, constraints)
    result["best"] = [(a+448, b+448) for a, b in result["best"]]
    if result["best"]:
        mask = np.zeros(800, dtype=bool)
        for a, b in result["best"]:
            mask[a:b] = True
        result["rows"] = [verify(job, mask.reshape(5, 160)) for job in jobs]
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
