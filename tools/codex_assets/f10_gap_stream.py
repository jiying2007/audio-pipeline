"""FE-F10-387. Check the integrated five-arm AEC against the offline adjustment."""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read, run


def compare(exes, data, n, arm, original, correction):
    output = original.astype("=f4")
    start = (200+n)*160+(448 if arm == 2 else 0)
    gain = (4095 if arm == 2 else 4097)/4096
    tail = 0.
    for j, value in enumerate(np.frombuffer(correction, "=f4"), start):
        delta = round(float(value)*gain*2**23)*2**-23
        total = original[arm].flat[j]-delta+tail
        output[arm].flat[j] = total
        tail = total-float(output[arm].flat[j])
    buf = output.tobytes()
    for exe in exes:
        p = subprocess.run([exe, str(n)], input=data, capture_output=True, timeout=15, check=True)
        if p.stderr or p.stdout != buf:
            raise ValueError("integrated output")
    return output.astype(float), digest(buf), float(tail)


def evaluate(base, trace, grid, stream, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90"]:
        raise ValueError("program drift")
    exes = [stream, Path(str(stream)+"san")]
    if [digest(p.read_bytes()) for p in exes] != ["9f703cea97aa9933dac64ff100a7e6f58853ac2e501cc93e6bb9cac8b1b7fe47","b0c7e0f3ccbf7e2f609b503075df7e94939a0ae9ebf953e627c8bf4c5b929bed"]:
        raise ValueError("integration drift")
    frozen = read(386, pin)["groups"][1]["rows"]
    prior = read(349, "f06b72947f535da4c635a20f2563cf4d4ec5b08003d717d6b636cc7868f5872a")["rows"]
    if len(prior) != 8:
        raise ValueError("coverage")
    rows = []
    for j, (row, clean, mix, x) in enumerate(inputs(prior)):
        if dry_run:
            continue
        n = row["key"][2]
        arm = {"single": 2, "double": 4}[row["arm"]]
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        if c != d:
            raise ValueError("correction")
        left, key, lo = compare(exes, clean, n, arm, a, c)
        right, other, hi = compare(exes, mix, n, arm, u, d)
        w = slice(200+n, 205+n)
        db = deviation(a[0], a[arm-1], left[arm], slice(200+n, 250+n))["delta_db"]
        baseline = u[arm, w]-a[arm, w]
        diff = right[arm, w]-left[arm, w]
        bound = np.spacing(np.abs(np.stack((left[arm, w], right[arm, w]))).astype("=f4")).astype(float).sum(0)
        metrics = dict(percent=row["percent"], key=row["key"], tail=[lo, hi], db=db,
                       weak=paired(diff, x)["error"]-paired(baseline, x)["error"],
                       changed=int(np.count_nonzero(diff-baseline)),
                       beyond=int((np.abs(diff-baseline) > bound).sum()),
                       recovery_ok=bool(db <= row["scores"][1] < row["scores"][0]))
        if any(frozen[j][k] != value for k, value in metrics.items()):
            raise ValueError("386 scoring")
        rows.append(dict(**metrics, clean=key, mix=other))
    if dry_run:
        return dict(pairs=len(prior))
    if len(rows) != 8:
        raise ValueError("pairs")
    met = sum(r["changed"] for r in rows) < 2108 and all(
        r["weak"] <= 0 and r["recovery_ok"] and not r["beyond"] for r in rows)
    return dict(met=met, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid", "stream"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
