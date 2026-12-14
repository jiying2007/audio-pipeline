"""FE-F10-385. Offline joint feasibility of adjacent output rounding choices."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read, run


def alternative(before, correction, rounded):
    exact = Fraction(float(before))-Fraction(float(correction))
    if exact == Fraction(float(rounded)):
        return None
    side = np.inf if exact > rounded else -np.inf
    other = float(np.nextafter(np.float32(rounded), np.float32(side)))
    if 2*exact != Fraction(other)+Fraction(float(rounded)):
        raise ValueError("not a midpoint")
    return other


def evaluate(base, trace, grid, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90"]:
        raise ValueError("program drift")
    points = read(350, pin)["points"]
    prior = read(349, "f06b72947f535da4c635a20f2563cf4d4ec5b08003d717d6b636cc7868f5872a")["rows"]
    if len(prior) != 8:
        raise ValueError("coverage")
    results = []
    for row, clean, mix, x in inputs(prior):
        if dry_run:
            continue
        arm = {"single": 2, "double": 4}[row["arm"]]
        n = row["key"][2]
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        if c != d:
            raise ValueError("correction")
        end = 200+n
        weak = slice(end, end+5)
        window = slice(end, end+50)
        baseline = u[arm, weak]-a[arm, weak]
        ref = paired(baseline, x)["error"]
        offsets = {}
        for i, step in enumerate(np.frombuffer(c, "=f4"), 448 if arm == 2 else 0):
            j = end*160+i
            for side, (signal, out) in enumerate(((a, g), (u, h))):
                other = alternative(signal[arm].flat[j], step, out[arm].flat[j])
                if other is not None:
                    if i in offsets:
                        raise ValueError("two-sided")
                    offsets[i] = (side, other)
        expected = {p["offset"] for p in points if (p["key"], p["percent"]) ==
                    (row["key"], row["percent"])}
        if set(offsets) != expected or len(offsets) != row["changed"] or len(offsets) > 6:
            raise ValueError("point coverage")
        choices = []
        for bits in range(1 << len(offsets)):
            streams = (g[arm].copy(), h[arm].copy())
            for k, (i, (side, other)) in enumerate(offsets.items()):
                if bits >> k & 1:
                    streams[side].flat[end*160+i] = other
            left, right = streams
            diff = right[weak]-left[weak]
            bound = np.spacing(np.abs(np.stack((left[weak], right[weak]))).astype("=f4")).astype(float).sum(0)
            if (not np.array_equal(np.abs(diff-baseline), np.abs((h[arm, weak]-g[arm, weak])-baseline))
                    or np.any(np.abs(diff-baseline) > bound)):
                raise ValueError("paired magnitude")
            err = paired(diff, x)["error"]-ref
            db = deviation(a[0], a[arm-1], left, window)["delta_db"]
            if bits == 0 and (err != row["delta"] or db != row["scores"][2]):
                raise ValueError("anchor")
            choices.append(dict(bits=bits, weak=err, db=db, recovery=bool(db <= row["scores"][1] < row["scores"][0])))
        results.append(dict(key=row["key"], percent=row["percent"], offsets=list(offsets),
                            target=row["scores"][1], choices=choices,
                            joint=sum(int(p["weak"] <= 0 and p["recovery"]) for p in choices)))
    if dry_run:
        return dict(pairs=len(prior))
    if sum(len(r["offsets"]) for r in results) != 23:
        raise ValueError("coverage")
    return dict(met=all(r["joint"] for r in results), rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
