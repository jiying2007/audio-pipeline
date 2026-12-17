"""FE-F10-353. Offline separable recovery bound on the 23 grid exceptions."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read, run


def choices(x, y, target, point):
    units = point["units"]
    step = F(1 if units > 0 else -1, 2**23)
    x, y, target = map(F, map(float, (x, y, target)))
    best = {}
    maximum = {}
    counts = dict(exact=0, paired=0)
    for k in range(abs(units)+1):
        l, r = x-k*step, y-k*step
        a, b = F(float(np.float32(float(l)))), F(float(np.float32(float(r))))
        if F(float(l)) != l or F(float(r)) != r:
            raise ValueError("intermediate rounding")
        if b-a != y-x:
            continue
        score = (a-target)**2
        for mode in ("exact", "paired"):
            if mode == "exact" and (a != l or b != r):
                continue
            counts[mode] += 1
            maximum[mode] = k
            if mode not in best or score < best[mode][0]:
                best[mode] = score, k, float(a), float(b)
    if any(maximum[m] != point[m] for m in counts):
        raise ValueError("prior bound")
    return best, counts


def evaluate(base, trace, grid, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90"]:
        raise ValueError("program drift")
    prior = read(352, pin)["rows"]
    arms = {(tuple(r["key"]), r["percent"]): r["arm"]
            for r in read(349, "f06b72947f535da4c635a20f2563cf4d4ec5b08003d717d6b636cc7868f5872a")["rows"]}
    points = read(350, "df4351205a647e516d521416c03fb60bee5fd113d1863e1a9b9005c6a16e6cf0")["points"]
    rows = []
    total = 0
    for row, clean, mix, x in inputs(prior):
        arm = {"single": 2, "double": 4}[arms[tuple(row["key"]), row["percent"]]]
        if dry_run:
            continue
        key = row["key"]
        n = key[2]
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        if c != d:
            raise ValueError("correction drift")
        end = 200+n
        w = slice(end, end+5)
        streams = {m: (g.copy(), h.copy()) for m in ("exact", "paired")}
        shared = g.copy()
        details = []
        for point in points:
            if (point["key"], point["percent"]) != (key, row["percent"]):
                continue
            i = point["offset"]
            j = end*160+i
            units = point["units"]
            if np.frombuffer(c, "=f4")[i-(448 if arm == 2 else 0)]*2.**23 != units:
                raise ValueError("step drift")
            total += abs(units)+1
            l, r = a[arm].flat[j], u[arm].flat[j]
            shared[arm].flat[j] = np.float32(l-np.copysign(point["exact"]*2.**-23, units))
            best, counts = choices(l, r, a[0].flat[j], point)
            for mode, (y, z) in streams.items():
                y[arm].flat[j], z[arm].flat[j] = best[mode][2:]
            details.append(dict(offset=i, counts=counts, max_units=point["exact"],
                                optimum={m: best[m][1] for m in streams}))
        def score(t):
            return deviation(t[0], t[arm-1], t[arm], slice(end, end+50))["delta_db"]
        if ([score(t) for t in (a, b, g, shared)] != row["scores"]
                or len(details) != row["changed"]):
            raise ValueError("recovery drift")
        scores = {}
        for mode, (y, z) in streams.items():
            delta = z[arm, w]-y[arm, w]
            if not np.array_equal(delta, u[arm, w]-a[arm, w]) or paired(delta, x) != row["weak"]:
                raise ValueError("weak drift")
            scores[mode] = score(y)
        if not scores["paired"] <= scores["exact"] <= row["scores"][3]:
            raise ValueError("bound order")
        rows.append(dict(key=key, percent=row["percent"], prior=row["scores"],
                         scores=scores, details=details))
    if dry_run:
        return dict(pairs=len(prior))
    if total != 135179 or len(rows) != 8:
        raise ValueError("coverage")
    met = {m: all(r["scores"][m] < r["prior"][0] and r["scores"][m] <= min(r["prior"][1:3])
                  for r in rows) for m in ("exact", "paired")}
    return dict(rows=rows, met=met, total=total)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
