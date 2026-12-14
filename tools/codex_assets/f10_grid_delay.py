"""FE-F10-389. Causal delayed residue within the known correction span."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
from pathlib import Path

import numpy as np

from f10_gap_stream import compare
from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read, run


def delayed(samples, correction, delay):
    output = np.empty_like(samples, dtype="=f4")
    ring = np.zeros(delay)
    for i, (s, d) in enumerate(zip(samples, correction)):
        pos = i % delay
        total = s-d+ring[pos]
        output[i] = total
        ring[pos] = total-output[i]
    for phase in range(delay):
        tail = 0.
        for i in range(phase, len(samples), delay):
            value = float(samples[i])-float(correction[i])+tail
            rounded = np.float32(value)
            if rounded != output[i]:
                raise ValueError("polyphase")
            tail = value-float(rounded)
        if tail != ring[phase]:
            raise ValueError("terminal residue")
    return output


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
    previous = read(388, pin)["rows"]
    frozen = read(387, "c553d75d0a71ffebee20a2a0c3f8da7cc2121f6cddc4e2a286856fe93cdc5f6f")["rows"]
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
        if key != frozen[j]["clean"] or other != frozen[j]["mix"]:
            raise ValueError("anchor")
        end = 200+n
        window = slice(end, end+5)
        baseline = u[arm, window]-a[arm, window]
        ref = paired(baseline, x)["error"]
        start = end*160+(448 if arm == 2 else 0)
        gain = (4095 if arm == 2 else 4097)/4096
        delta = np.ldexp(np.rint(np.ldexp(np.frombuffer(c, "=f4").astype(float), 23)*gain), -23)
        section = slice(start, start+len(delta))
        def output(signal, delay):
            y = signal[arm].copy()
            y.flat[section] = delayed(y.flat[section], delta, delay)
            return y
        results = []
        for delay in range(1, 17):
            l, r = output(a, delay), output(u, delay)
            diff = r[window]-l[window]
            bound = np.spacing(np.abs(np.stack((l[window], r[window]))).astype("=f4")).astype(float).sum(0)
            db = deviation(a[0], a[arm-1], l, slice(end, end+50))["delta_db"]
            result = dict(weak=paired(diff, x)["error"]-ref, db=db,
                          changed=int(np.count_nonzero(diff-baseline)),
                          beyond=int((np.abs(diff-baseline) > bound).sum()),
                          recovery_ok=bool(db <= row["scores"][1] < row["scores"][0]))
            if delay == 1 and (not np.array_equal(l, left[arm]) or not np.array_equal(r, right[arm])
                    or any(v != frozen[j][k] for k, v in result.items())
                    or previous[j]["original"]["weak"] != result["weak"]):
                raise ValueError("delay one")
            results.append(result)
        return dict(key=row["key"], percent=row["percent"], arm=row["arm"], results=results)
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, enumerate(jobs)))
    summary = []
    for i in range(16):
        group = [r["results"][i] for r in rows]
        summary.append(dict(delay=i+1, weak_fail=sum(v["weak"] > 0 for v in group),
                            recovery_fail=sum(not v["recovery_ok"] for v in group),
                            beyond=sum(v["beyond"] for v in group),
                            changed=sum(v["changed"] for v in group)))
    good = [s["delay"] for s in summary if s["changed"] < 2108
            and not (s["weak_fail"] or s["recovery_fail"] or s["beyond"])]
    return dict(summary=summary, rows=rows, good=good)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid", "stream"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
