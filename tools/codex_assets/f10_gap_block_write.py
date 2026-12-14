"""Fixed write masks with continuous feedback, development data only."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read


def observations(base, candidate, pin, dry_run):
    if [digest(p.read_bytes()) for p in (base, candidate)] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "113030e47f61a1165a4433e1bd4ec5166a62e8898330601e1a61c01d0da36a57"]:
        raise ValueError("program drift")
    rows = read(399, pin)["runs"][16]
    extra = read(392, "8f95d8916c28b65951fa39d16616731284bfe8dd7489ff90c22c3fdaf939c7c1")["rows"]
    prior = read(390, "b09347954dbc8a0953661317b7e814abc0c06042fa167683059af48b0559f5c0")["levels"]
    anchors = {(int(level), tuple(r["key"])): r for level, data in prior.items() for r in data["rows"]}
    jobs = [dict(r, target=True) for r in rows]
    jobs += [dict(r, branch="single", recovery=r["recovery_delta"], weak=r["weak_delta"])
             for r in extra if r["active"] and not r["target"]]
    if len(jobs) != 14 or len({(r["percent"], tuple(r["key"])) for r in jobs}) != 14:
        raise ValueError("coverage")
    if dry_run:
        return
    for row, clean, mix, x in inputs(jobs):
        n = row["key"][2]
        arm, start, stop = (2, 448, 640) if row["branch"] == "single" else (4, 0, 767)
        end = 200+n
        anchor = anchors[row["percent"], tuple(row["key"])][row["branch"]]

        def render(data):
            a, b = [subprocess.run([p, str(n)], input=data, check=True, timeout=15,
                                    capture_output=True) for p in (base, candidate)]
            if a.stderr or not b.stderr:
                raise ValueError("trace")
            y, z = [np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160).astype(float) for p in (a, b)]
            if not np.isfinite([y, z]).all() or not np.array_equal(y[[0, 1, 3]], z[[0, 1, 3]]):
                raise ValueError("controls")
            idx = np.flatnonzero(y[arm] != z[arm])-end*160
            if not len(idx) or min(idx) < start or max(idx) >= stop:
                raise ValueError("support")
            return y[:, end:end+50].copy(), z[arm, end:end+50].copy()

        a, b = render(clean)
        u, v = render(mix)
        old, new = u[arm, :5]-a[arm, :5], v[:5]-b[:5]
        db = [deviation(a[0], a[arm-1], y, slice(None))["delta_db"] for y in (a[arm], b)]
        before = paired(old, x)
        if (before != anchor["baseline"] or db[0] != anchor["base"] or db[1]-db[0] != row["recovery"]
                or paired(new, x)["error"]-before["error"] != row["weak"]):
            raise ValueError("anchor")
        bound = np.spacing(np.abs(np.stack((v[:5], b[:5]))).astype("=f4")).astype(float).sum(0)
        if np.any(np.abs(new-old) > bound):
            raise ValueError("spacing")
        yield row, a[0], a[arm-1], a[arm], b, old, new, x


def exact_squares(*signals):
    # Represent all float samples on the same exact binary lattice.
    ratios = [[float(v).as_integer_ratio() for v in s.flat] for s in signals]
    scale = max(d for signal in ratios for _, d in signal)
    return [[n*(scale//d) for n, d in signal] for signal in ratios]


def costs(job):
    row, target, _, base, out, old, new, x = job
    a, b, t = exact_squares(base, out, target)
    u, v, s = exact_squares(old, new, x)
    rec = [(j-k)**2-(i-k)**2 for i, j, k in zip(a, b, t)]
    weak = [(j-k)**2-(i-k)**2 for i, j, k in zip(u, v, s)]
    return rec, weak, sum((i-k)**2 for i, k in zip(a, t))


def verify(job, mask):
    row, target, zero, base, out, old, new, x = job
    action = base.copy()
    action[:5] = np.where(mask, out[:5], base[:5])
    db = [deviation(target, zero, y, slice(None))["delta_db"] for y in (base, action)]
    weak = paired(np.where(mask, new, old), x)["error"]-paired(old, x)["error"]
    return dict(key=row["key"], percent=row["percent"], target=row["target"],
                recovery=db[1]-db[0], weak=weak,
                safe=bool(weak <= 0 and (db[1] < db[0] if row["target"] else db[1] <= db[0])))


def subsets(values):
    sums = [0]
    for value in values:
        sums += [v+value for v in sums]
    return sums


def search(jobs, first, end, width):
    blocks = [slice(i, min(i+width, end)) for i in range(first, end, width)]
    count = 1 << len(blocks)
    valid = list(range(count))
    gains = []
    for job in jobs:
        rec, weak, denom = costs(job)
        a, b = [subsets([sum(values[part]) for part in blocks]) for values in (rec, weak)]
        if (a[-1], b[-1]) != (sum(rec), sum(weak)):
            raise ValueError("block sums")
        target = job[0]["target"]
        valid = [i for i in valid if b[i] <= 0 and (a[i] < 0 if target else a[i] <= 0)]
        if target:
            gains.append((a, denom))
    summary = dict(count=count, feasible=len(valid), width=width, first=first, end=end)
    if valid:
        def rank(i):
            runs = bin(i & ~(i << 1)).count("1")
            return runs, max(Fraction(a[i], d) for a, d in gains), i
        best = min(valid, key=rank)
        mask = np.zeros(800, dtype=bool)
        for j, part in enumerate(blocks):
            mask[part] = bool(best & (1 << j))
        summary.update(mask=best, rows=[verify(job, mask.reshape(5, 160)) for job in jobs])
    return summary


def evaluate(base, candidate, pin, dry_run):
    jobs = list(observations(base, candidate, pin, dry_run))
    if dry_run:
        return dict(targets=12, controls=2)
    return {name: search([j for j in jobs if j[0]["branch"] == name], *params)
            for name, params in (("single", (448, 640, 16)), ("double", (0, 767, 48)))}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
