"""FE-F10-339. Exact first-gap FMA error decomposition and whole-frame bounds."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_partition_stress import IDS, RATE, cases, deviation, digest, paired, read


def residual(record):
    e, gain, delta, y = record
    exact = F(float(e))-F(float(gain))*F(float(delta))
    error = F(float(y))-exact
    neighbor = np.nextafter(y, np.float32(-np.inf if error > 0 else np.inf))
    width = abs(F(float(neighbor))-F(float(y)))
    if 2*abs(error) > width or (2*abs(error) == width and int(y.view(np.uint32)) & 1):
        raise ValueError("rounding")
    return error


def replay(programs, buf, n):
    results = [subprocess.run([p, str(n)], input=buf, capture_output=True,
                              timeout=15, check=True) for p in programs]
    base, fused, trace, san = results
    if (base.stderr or fused.stderr or fused.stdout != trace.stdout
            or trace.stdout != san.stdout or trace.stderr != san.stderr):
        raise ValueError("instrumentation drift")
    old, new = [np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160) for p in (base, fused)]
    records = np.frombuffer(trace.stderr, "=f4").reshape(767, 4)
    start = 200+n
    if (not np.isfinite(records).all() or not np.isfinite(old).all() or not np.isfinite(new).all()
            or old[[0, 1, 3]].tobytes() != new[[0, 1, 3]].tobytes()
            or old[2, :start].tobytes() != new[2, :start].tobytes()
            or old[2, start:].ravel()[767:].tobytes() != new[2, start:].ravel()[767:].tobytes()
            or old[2, start:].ravel()[:767].tobytes() != records[:, 0].tobytes()
            or new[2, start:].ravel()[:767].tobytes() != records[:, 3].tobytes()):
        raise ValueError("sample identity")
    return old.astype(float), new.astype(float), records, [residual(r) for r in records]


def evaluate(base, fused, trace, pin, dry_run):
    programs = [base, fused, trace, Path(str(trace)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "cc3cadb376a403ed771c0a0808df9119fa8820462f963b37a03018245e0b0bbc",
            "437e31135159ebc5bc81dc9824209686691a1712977c31a815ef439ccb700378",
            "7ad2cec9dbace6fb05e3d0b50835f9fc41c2899f0e548671754396cb31d218a5"]:
        raise ValueError("program drift")
    try:
        residual(np.array([1., .5, 1., .6], dtype="=f4"))
    except ValueError:
        pass
    else:
        raise ValueError("corruption accepted")
    prior = [r for r in read(337, pin)["rows"] if r["arm"] == "single" and r["gain"]]
    frozen = {(tuple(r["key"]), r["onset"]): r for r in prior}
    keys = sorted({k for k, _ in frozen})
    onsets = (160, 175, 176, 190)
    if len(prior) != 16 or len(keys) != 4 or set(frozen) != {(k, t) for k in keys for t in onsets}:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(frozen))
    sources = {case["case"]: (int((case["window_sec"][0]-.5)*RATE), mic, ref)
               for case, _, mic, ref in cases(IDS)}

    def analyze(key):
        case, ch, n = key
        start, mic, ref = sources[case]
        region = slice(start, start+64000)
        raw = np.column_stack((mic[region, ch].reshape(-1, 160),
                               ref[region].reshape(-1, 160))).astype("=i2")
        end = 200+n
        window = slice(end, end+5)
        a, b, clean, rounding = replay(programs, raw.tobytes(), n)
        def score(y):
            return deviation(a[0], a[1], y, slice(end, end+50))["delta_db"]
        baseline = score(a[2])
        active = score(b[2])
        segments = []
        for lo in range(5):
            for hi in range(lo+1, 6):
                y = a[2].copy()
                y[end+lo:end+hi] = b[2, end+lo:end+hi]
                segments.append(dict(lo=lo, hi=hi, recovery=score(y), worse=0, beyond=0))
        rows = []
        for t in onsets:
            anchor = frozen[key, t]
            times = np.arange(32000-160*(end-t), 32800)/RATE
            chirp = np.rint(750*np.sin(2*np.pi*(211*times+13*times**2))).reshape(-1, 160)
            x = chirp[-5:]/32768.
            data = raw.astype(float)
            data[t:end+5, :160] += chirp
            buf = data.astype("=i2").tobytes()
            if digest(buf) != anchor["mix"] or active != anchor["recovery"]:
                raise ValueError("fixture")
            u, v, mixed, errors = replay(programs, buf, n)
            if (not np.array_equal(a[:, :t], u[:, :t]) or not np.array_equal(b[:, :t], v[:, :t])
                    or clean[:, 1:3].tobytes() != mixed[:, 1:3].tobytes()):
                raise ValueError("correction drift")
            before = u[2, window]-a[2, window]
            after = v[2, window]-b[2, window]
            diff = after-before
            if any(F(float(d)) != m-c for d, m, c in zip(diff.ravel(), errors, rounding)):
                raise ValueError("unexplained difference")
            p, q = paired(before, x), paired(after, x)
            bound = np.spacing(np.abs(np.stack((v[2, window], b[2, window]))).astype("=f4")).astype(float).sum(0)
            beyond = np.abs(diff) > bound
            if p != anchor["baseline"] or q != anchor["candidate"] or beyond.sum() != anchor["beyond"]:
                raise ValueError("metric drift")
            contribution = (diff*(after+before-2*x)).sum(axis=1)/np.sum(x*x)
            if abs(contribution.sum()-(q["error"]-p["error"])) > 1e-14:
                raise ValueError("decomposition")
            rows.append(dict(onset=t, delta=q["error"]-p["error"], frames=contribution.tolist(),
                             changes=int(np.count_nonzero(diff)), peak=int(np.argmax(np.abs(diff)))))
            for s in segments:
                w = slice(s["lo"], s["hi"])
                z = before.copy()
                z[w] = after[w]
                s["worse"] += int(paired(z, x)["error"] > p["error"])
                s["beyond"] += int(beyond[w].sum())
        return dict(key=key, baseline=baseline, active=active, rows=rows, segments=segments)

    with ThreadPoolExecutor(max_workers=4) as pool:
        views = list(pool.map(analyze, keys))
    feasible = []
    for group in zip(*(v["segments"] for v in views)):
        if all(s["recovery"] < v["baseline"] and not s["worse"] and not s["beyond"]
               for s, v in zip(group, views)):
            feasible.append([group[0]["lo"], group[0]["hi"]])
    return dict(met=True, feasible=feasible, views=views)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "fused", "trace"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
