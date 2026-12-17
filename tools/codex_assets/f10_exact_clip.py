"""FE-F10-351. Verify independently clipped streams against the grid replay."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_grid_exactness import audit, inputs, limits
from f10_window_grid import deviation, digest, paired, read, run


def clip(binary, data, n, arm, base, grid, correction):
    ordinary, san = [subprocess.run([p, str(n)], input=data, capture_output=True,
                                    timeout=15, check=True) for p in binary]
    if ordinary.stderr or san.stderr or ordinary.stdout != san.stdout:
        raise ValueError("sanitizer")
    expected = grid.astype("=f4")
    changed = []
    for i, step in enumerate(np.frombuffer(correction, "=f4"), 448 if arm == 2 else 0):
        j = (200+n)*160+i
        x = base[arm].flat[j]
        error, _ = audit(x, step, grid[arm].flat[j])
        if error:
            bound = limits(x, 0., step)
            value = x-np.copysign(np.ldexp(float(bound["exact"]), -23), step)
            if np.float32(value) != value:
                raise ValueError("inexact")
            expected[arm].flat[j] = value
            changed.append(i)
    if ordinary.stdout != expected.tobytes():
        raise ValueError("control or clipping drift")
    return expected.astype(float), changed


def evaluate(base, trace, grid, clipper, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    binary = [clipper, Path(str(clipper)+"san")]
    if [digest(p.read_bytes()) for p in programs+binary] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90",
            "b3becaa78b5cc410796059a59c969ddeecec335148df0c66d29f38df68e93c43",
            "d7e7958999b89e5f6ec70fe78d22cd39193e0b54bcd5cca22404de9e0d606369"]:
        raise ValueError("program drift")
    prior = read(349, "f06b72947f535da4c635a20f2563cf4d4ec5b08003d717d6b636cc7868f5872a")["rows"]
    points = read(350, pin)["points"]
    rows = []
    for row, clean, mix, x in inputs(prior):
        if dry_run:
            continue
        n = row["key"][2]
        arm = {"single": 2, "double": 4}[row["arm"]]
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        y, left = clip(binary, clean, n, arm, a, g, c)
        z, right = clip(binary, mix, n, arm, u, h, d)
        expected = [p["offset"] for p in points if p["key"] == row["key"]
                    and p["percent"] == row["percent"]]
        if c != d or sorted(left+right) != expected:
            raise ValueError("position drift")
        end = 200+n
        w = slice(end, end+5)
        scores = [deviation(t[0], t[arm-1], t[arm], slice(end, end+50))["delta_db"]
                  for t in (a, b, g, y)]
        old, new = u[arm, w]-a[arm, w], z[arm, w]-y[arm, w]
        previous = paired(h[arm, w]-g[arm, w], x)
        p, q = paired(old, x), paired(new, x)
        if (not np.isfinite(scores).all() or scores[:3] != row["scores"] or previous != row["weak"]
                or previous["error"]-p["error"] != row["delta"]):
            raise ValueError("metrics")
        diff = np.abs(new-old)
        bound = np.spacing(np.abs(np.stack((z[arm, w], y[arm, w]))).astype("=f4")).astype(float).sum(0)
        rows.append(dict(key=row["key"], percent=row["percent"], left=left, right=right,
                         scores=scores, delta=q["error"]-p["error"], peak=float(diff.max()),
                         changed=int(np.count_nonzero(diff)), beyond=int((diff > bound).sum())))
    if dry_run:
        return dict(pairs=len(prior))
    if len(rows) != 8:
        raise ValueError("coverage")
    met = sum(r["changed"] for r in rows) < 23 and all(
        r["delta"] <= 0 and not r["beyond"] and r["scores"][3] < r["scores"][0]
        and r["scores"][3] <= min(r["scores"][1:3]) for r in rows)
    return dict(met=met, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid", "clipper"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
