"""FE-F10-352. Offline shared grid bound and adjacent PCM counterexamples."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_grid_exactness import audit, inputs
from f10_window_grid import deviation, digest, paired, read, run


def witness(k):
    if not 0 < abs(k) < 2**20:
        raise ValueError("step outside proof domain")
    step = np.float32(k*2.**-23)
    sign = 1 if k > 0 else -1
    echo = np.float32(sign*(.5+2.**-25)-float(step))
    pcm = np.array([0, sign], dtype="=f4") / np.float32(32768)
    before = pcm-echo
    after = before-step
    for x, y in zip(before, after):
        audit(x, step, y)
        if audit(x, np.float32(0), x)[0]:
            raise ValueError("zero correction")
    if (float(before[1])-float(before[0]) != sign*2.**-15
            or abs(float(after[1])-float(after[0])-sign*2.**-15) != 2.**-25):
        raise ValueError("adjacent PCM witness")


def evaluate(base, trace, grid, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90"]:
        raise ValueError("program drift")
    clips = read(351, pin)["rows"]
    points = read(350, "df4351205a647e516d521416c03fb60bee5fd113d1863e1a9b9005c6a16e6cf0")["points"]
    prior = read(349, "f06b72947f535da4c635a20f2563cf4d4ec5b08003d717d6b636cc7868f5872a")["rows"]
    rows, steps = [], set()
    count = 0
    for row, clean, mix, x in inputs(prior):
        if dry_run:
            continue
        key, level = row["key"], row["percent"]
        clip, = [r for r in clips if r["key"] == key and r["percent"] == level]
        bounds = {p["offset"]: p for p in points if p["key"] == key and p["percent"] == level}
        if sorted(bounds) != sorted(clip["left"]+clip["right"]):
            raise ValueError("position drift")
        n = key[2]
        arm = {"single": 2, "double": 4}[row["arm"]]
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        if c != d:
            raise ValueError("grid mismatch")
        end = 200+n
        y, z = a.copy(), u.copy()
        for i, step in enumerate(np.frombuffer(c, "=f4"), 448 if arm == 2 else 0):
            count += 1
            j = end*160+i
            k = int(float(step)*2.**23)
            steps.add(k)
            if i in bounds:
                point = bounds[i]
                if k != point["units"] or point["exact"] != point["paired"]:
                    raise ValueError("bound drift")
                step = np.float32(np.copysign(point["exact"]*2.**-23, step))
                steps.add(int(float(step)*2.**23))
            for src, dst in ((a, y), (u, z)):
                q = src[arm].flat[j]
                result = np.float32(q-float(step))
                if audit(q, step, result)[0]:
                    raise ValueError("shared rounding")
                dst[arm].flat[j] = result
        w = slice(end, end+5)
        old, new = u[arm, w]-a[arm, w], z[arm, w]-y[arm, w]
        previous = paired(h[arm, w]-g[arm, w], x)
        p = paired(old, x)
        scores = [deviation(t[0], t[arm-1], t[arm], slice(end, end+50))["delta_db"]
                  for t in (a, b, g, y)]
        if (not np.isfinite(scores).all() or scores[:3] != row["scores"]
                or previous != row["weak"] or previous["error"]-p["error"] != row["delta"]
                or not np.array_equal(old, new) or paired(new, x) != p):
            raise ValueError("metric drift")
        rows.append(dict(key=key, percent=level, scores=scores, weak=p, changed=len(bounds)))
    if dry_run:
        return dict(pairs=len(prior))
    if len(rows) != 8 or count != 3836 or sum(r["changed"] for r in rows) != 23:
        raise ValueError("coverage")
    steps.discard(0)
    for k in sorted(steps):
        witness(k)
    met = all(r["scores"][3] <= min(r["scores"][1:3]) and r["scores"][3] < r["scores"][0]
              for r in rows)
    return dict(met=met, rows=rows, signed_steps=len(steps), max_units=max(map(abs, steps)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
