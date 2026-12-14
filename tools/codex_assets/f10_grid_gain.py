"""FE-F10-383. Scale quantized corrections with one dyadic gain per experiment."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read, run


def scaled(units, sign, power):
    denominator = 1 << power
    q, r = np.divmod(units*(denominator+sign), denominator)
    rounded = q+((2*r > denominator) | ((2*r == denominator) & (q % 2 == 1)))
    expected = np.rint(units.astype(float)*(1+sign/denominator))
    if not np.array_equal(rounded, expected) or np.abs(rounded).max() >= 2**24:
        raise ValueError("grid rounding")
    return np.ldexp(rounded.astype("=f4"), -23)


def evaluate(base, trace, grid, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90"]:
        raise ValueError("program drift")
    prior = read(349, pin)["rows"]
    if len(prior) != 8:
        raise ValueError("coverage")
    trials = [(0, 0)]+[(s, k) for k in range(4, 13) for s in (-1, 1)]
    groups = [dict(sign=s, power=k, rows=[]) for s, k in trials]
    for row, clean, mix, x in inputs(prior):
        if dry_run:
            continue
        n = row["key"][2]
        arm = {"single": 2, "double": 4}[row["arm"]]
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        if c != d:
            raise ValueError("reference")
        end = 200+n
        units = np.ldexp(np.frombuffer(c, "=f4").astype(float), 23)
        if not np.array_equal(units, units.astype(np.int64)) or np.abs(units).max() >= 2**24:
            raise ValueError("grid")
        begin = end*160+(448 if arm == 2 else 0)
        section = slice(begin, begin+len(units))
        window = slice(end, end+50)
        weak = slice(end, end+5)
        baseline = u[arm, weak]-a[arm, weak]
        anchor = paired(baseline, x)["error"]
        def score(y):
            return deviation(a[0], a[arm-1], y, window)["delta_db"]
        if [score(t[arm]) for t in (a, b, g)] != row["scores"]:
            raise ValueError("recovery baseline")
        for group in groups:
            delta = scaled(units.astype(np.int64), group["sign"], group["power"])
            def apply(signal):
                out = signal[arm].astype("=f4")
                out.reshape(-1)[section] -= delta
                return out.astype(float)
            left, right = apply(a), apply(u)
            diff = right[weak]-left[weak]
            err = paired(diff, x)["error"]-anchor
            bound = np.spacing(np.abs(np.stack((left[weak], right[weak]))).astype("=f4")).astype(float).sum(0)
            changed = int(np.count_nonzero(diff-baseline))
            beyond = int((np.abs(diff-baseline) > bound).sum())
            recovery = score(left)
            if group["sign"] == 0 and (not np.array_equal(left, g[arm]) or
                    not np.array_equal(right, h[arm]) or err != row["delta"]
                    or changed != row["changed"] or beyond != row["beyond"]):
                raise ValueError("control")
            if not np.isfinite([err, recovery]).all():
                raise ValueError("nonfinite")
            group["rows"].append(dict(key=row["key"], percent=row["percent"], weak=err,
                                      changed=changed, beyond=beyond, db=recovery,
                                      versus349=recovery-row["scores"][2],
                                      recovery_ok=bool(recovery <= row["scores"][1] < row["scores"][0])))
    if dry_run:
        return dict(pairs=len(prior), settings=len(groups))
    for group in groups:
        rows = group["rows"]
        group.update(changed=sum(r["changed"] for r in rows), beyond=sum(r["beyond"] for r in rows),
                     weak_fail=sum(bool(r["weak"] > 0) for r in rows),
                     recovery_fail=sum(not r["recovery_ok"] for r in rows))
        group["met"] = group["changed"] < 2108 and not any(
            group[k] for k in ("beyond", "weak_fail", "recovery_fail"))
    return dict(groups=groups, met=any(g["met"] for g in groups))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
