"""FE-F10-388. Causal rounding carry, frame crossings and paired error energy."""
from concurrent.futures import ThreadPoolExecutor
from f10_gap_stream import compare
import argparse
import json
from pathlib import Path

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read, run


def replay(a, u, arm, end, c, x, reset=False, factor=1.):
    start = 448 if arm == 2 else 0
    gain = (4095 if arm == 2 else 4097)/4096
    units = np.rint(np.ldexp(np.frombuffer(c, "=f4").astype(float), 23)*gain)
    delta = np.ldexp(units, -23)
    first = end*160+start
    def apply(signal):
        y = signal[arm].copy()
        errors = np.zeros(800)
        carry = 0.
        for i, d in enumerate(delta, start):
            if reset and i % 160 == 0:
                carry = 0.
            total = y.flat[end*160+i]-d+factor*carry
            y.flat[end*160+i] = np.float32(total)
            carry = total-y.flat[end*160+i]
            errors[i] = carry
        if (not np.array_equal(y.flat[:first], signal[arm].flat[:first]) or
                not np.array_equal(y.flat[first+len(delta):], signal[arm].flat[first+len(delta):])):
            raise ValueError("outside")
        return y, errors
    left, e = apply(a)
    right, f = apply(u)
    w = slice(end, end+5)
    base = u[arm, w]-a[arm, w]
    pair = right[w]-left[w]
    diff = pair-base
    contribution = ((pair-x)**2-(base-x)**2)/np.sum(x*x)
    weak = paired(pair, x)["error"]-paired(base, x)["error"]
    carry = f-e
    incoming = np.r_[0., carry[:-1]]*factor
    if reset:
        incoming[::160] = 0.
    limit = start+len(delta)
    incoming[limit:] = 0.
    if not np.array_equal(diff.ravel(), incoming-carry) or abs(weak-contribution.sum()) > 1e-14:
        raise ValueError("energy attribution")
    bound = np.spacing(np.abs(np.stack((left[w], right[w]))).astype("=f4")).astype(float).sum(0)
    def score(y):
        return deviation(a[0], a[arm-1], y, slice(end, end+50))["delta_db"]
    result = dict(weak=weak, db=score(left), changed=int(np.count_nonzero(diff)),
                  beyond=int((np.abs(diff) > bound).sum()), tail=[e[limit-1], f[limit-1]])
    points = [[i, incoming[i], carry[i], contribution.flat[i]]
              for i in np.flatnonzero(diff).tolist()]
    return result, points, (left, right), (e, f)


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
    frozen = read(387, pin)["rows"]
    prior = read(349, "f06b72947f535da4c635a20f2563cf4d4ec5b08003d717d6b636cc7868f5872a")["rows"]
    if len(prior) != 8:
        raise ValueError("coverage")
    jobs = list(inputs(prior))
    if dry_run:
        return dict(pairs=len(jobs))
    def trial(item):
        j, (row, clean, mix, x) = item
        n = row["key"][2]
        arm = {"single": 2, "double": 4}[row["arm"]]
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        if c != d:
            raise ValueError("correction")
        left, key, lo = compare(exes, clean, n, arm, a, c)
        right, other, hi = compare(exes, mix, n, arm, u, d)
        ref = frozen[j]
        one, points, ys, tails = replay(a, u, arm, 200+n, c, x)
        two, _, zs, _ = replay(a, u, arm, 200+n, c, x, reset=True)
        if (key != ref["clean"] or other != ref["mix"] or ref["key"] != row["key"]
                or ref["percent"] != row["percent"] or any(ref[k] != v for k, v in one.items())
                or not np.array_equal(ys[0], left[arm]) or not np.array_equal(ys[1], right[arm])):
            raise ValueError("387 drift")
        changes = [np.flatnonzero(y != z).tolist() for y, z in zip(ys, zs)]
        if any(t < 160*(200+n+1) for group in changes for t in group):
            raise ValueError("prefix")
        return dict(key=ref["key"], percent=ref["percent"], points=points,
                    boundary=[t[159:799:160].tolist() for t in tails],
                    original=one, reset=two, changes=changes,
                    recovery_ok=bool(two["db"] <= row["scores"][1] < row["scores"][0]))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, enumerate(jobs)))
    return dict(rows=rows, met=all(r["recovery_ok"] and not r["reset"]["beyond"]
                and r["reset"]["weak"] <= 0 for r in rows) and
                sum(r["reset"]["changed"] for r in rows) < 2108)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid", "stream"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
