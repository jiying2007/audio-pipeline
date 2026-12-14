"""Exact interval constraints with the additional historical recovery comparator."""
import argparse
from itertools import accumulate
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_block_write import costs, exact_squares, observations, verify
from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, read


def feasible(constraints):
    spans = [(a, b) for a in range(192) for b in range(a+1, 193)]
    size = len(spans)
    singles = set(range(size))
    starts = [i*(385-i)//2 for i in range(193)]
    pairs = [((1 << size)-1) ^ ((1 << starts[b+1])-1) if b < 192 else 0 for a, b in spans]
    for values, cap in constraints:
        p = list(accumulate(values, initial=0))
        sums = [p[b]-p[a] for a, b in spans]
        indices = sorted(range(size), key=sums.__getitem__)
        compatible = j = 0
        for i in reversed(indices):
            while j < size and sums[indices[j]] <= cap-sums[i]:
                compatible |= 1 << indices[j]
                j += 1
            pairs[i] &= compatible
        singles = {i for i in singles if sums[i] <= cap}
        if not singles and not any(pairs):
            break
    for i in sorted(singles):
        yield (spans[i],)
    for i, bits in enumerate(pairs):
        while bits:
            bit = bits & -bits
            yield spans[i], spans[bit.bit_length()-1]
            bits ^= bit


def evaluate(base, candidate, window, pin, dry_run):
    if digest(window.read_bytes()) != "0415b3614cc6ff9e6b1e7791c9014de4651aef807e50e158b44538252f0a6f1a":
        raise ValueError("window program")
    jobs = [j for j in observations(base, candidate, pin, dry_run) if j[0]["branch"] == "single"]
    if dry_run:
        return dict(targets=8, controls=2)
    history = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    constraints, limits, deltas = [], [], []
    for job, (row, data, _, _) in zip(jobs, inputs([j[0] for j in jobs])):
        _, target, zero, baseline, out, *_ = job
        n = row["key"][2]
        result = subprocess.run([window, str(n)], input=data, capture_output=True, check=True, timeout=15)
        old = np.frombuffer(result.stdout, "=f4").reshape(5, 400, 160).astype(float)[:, 200+n:250+n]
        anchor, = [r["single"] for r in history[str(row["percent"])]["rows"] if r["key"] == row["key"]]
        score = deviation(target, zero, old[2], slice(None))["delta_db"]
        if (result.stderr or not np.array_equal(old[:2], [target, zero]) or score != anchor["candidate"]):
            raise ValueError("historical replay")
        deltas.append(score-anchor["base"])
        rec, weak, _ = costs(job)
        constraints.extend([(rec[448:640], -int(row["target"])), (weak[448:640], 0)])
        a, b, t, h = exact_squares(baseline, out, target, old[2])
        diff = [(y-z)**2-(x-z)**2 for x, y, z in zip(a, b, t)]
        limit = sum((y-z)**2-(x-z)**2 for x, y, z in zip(a, h, t))
        limits.append((list(accumulate(diff[448:640], initial=0)), limit))
    if len(limits) != 10:
        raise ValueError("coverage")

    def rank(parts):
        return len(parts), -sum(b-a for a, b in parts), parts

    def validate(parts):
        mask = np.zeros(800, dtype=bool)
        for a, b in parts:
            mask[448+a:448+b] = True
        rows = []
        for job, delta in zip(jobs, deltas):
            row = verify(job, mask.reshape(5, 160))
            row["vs342"] = row["recovery"]-delta
            rows.append(row)
        return dict(intervals=[(a+448, b+448) for a, b in parts], rows=rows)

    count, retained = [0, 0], [0, 0]
    best = prior = None
    for parts in feasible(constraints):
        count[len(parts)-1] += 1
        if prior is None or rank(parts) < rank(prior):
            prior = parts
        if all(sum(p[b]-p[a] for a, b in parts) <= cap for p, cap in limits):
            retained[len(parts)-1] += 1
            if best is None or rank(parts) < rank(best):
                best = parts
    if count != [223, 91194] or prior != ((20, 48),):
        raise ValueError("selection drift")
    return dict(count=count, retained=retained, prior=validate(prior),
                best=validate(best) if best else None)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate", "window"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
