"""FE-F10-386. Gap-type dependent dyadic adjustment before unchanged feedback."""
from f10_grid_feedback import apply
from f10_grid_gain import scaled
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read, run


def evaluate(base, trace, grid, feedback, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90"]:
        raise ValueError("program drift")
    probes = [feedback, Path(str(feedback)+"san")]
    if [digest(p.read_bytes()) for p in probes] != ["210dab41b9e4ee1cfa47d6d50ca4a5fa1824b98bdf106af2c67783470fbef202","a5788fdb8fec0103d84eea4cd6da9872ae8f9867ce1acc237a95b7485c27c60f"]:
        raise ValueError("feedback identity")
    for exe in probes:
        for bad in (bytes(7), np.array([np.nan, 0], dtype="=f4").tobytes()):
            p = subprocess.run([exe, "on"], input=bad, capture_output=True, timeout=15)
            if p.returncode != 3 or p.stdout or p.stderr:
                raise ValueError("invalid input")
    control = read(384, pin)["groups"][1]
    if not control["feedback"]:
        raise ValueError("anchor")
    prior = read(349, "f06b72947f535da4c635a20f2563cf4d4ec5b08003d717d6b636cc7868f5872a")["rows"]
    if len(prior) != 8:
        raise ValueError("coverage")
    groups = [dict(adjusted=enabled, rows=[]) for enabled in (False, True)]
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
            delta = np.frombuffer(c, "=f4")
            if group["adjusted"]:
                delta = scaled(units.astype(np.int64), -1 if arm == 2 else 1, 12)
            left, e = apply(probes, a[arm], section, delta, True)
            right, f = apply(probes, u[arm], section, delta, True)
            diff = right[weak]-left[weak]
            err = paired(diff, x)["error"]-anchor
            bound = np.spacing(np.abs(np.stack((left[weak], right[weak]))).astype("=f4")).astype(float).sum(0)
            changed = int(np.count_nonzero(diff-baseline))
            beyond = int((np.abs(diff-baseline) > bound).sum())
            recovery = score(left)
            if not group["adjusted"]:
                anchor_row = control["rows"][len(group["rows"])]
                if (row["key"] != anchor_row["key"] or row["percent"] != anchor_row["percent"]
                        or recovery != anchor_row["db"] or err != anchor_row["weak"]
                        or [e, f] != anchor_row["tail"] or changed != anchor_row["changed"]
                        or beyond != anchor_row["beyond"]):
                    raise ValueError("384 drift")
            if not np.isfinite([err, recovery]).all():
                raise ValueError("nonfinite")
            group["rows"].append(dict(key=row["key"], percent=row["percent"], weak=err,
                                      changed=changed, beyond=beyond, db=recovery, tail=[e, f],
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
    if any(groups[0][k] != control[k] for k in ("changed", "beyond", "weak_fail", "recovery_fail")):
        raise ValueError("384 control")
    return dict(groups=groups, met=any(g["met"] for g in groups))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid", "feedback"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
