"""FE-F10-56. Differential checks for the rolling S16 implementation."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from sparse_path import protocol, sparse


def packed(mic, ref):
    x = np.column_stack([np.asarray(v).reshape(400, 160) for v in (mic, ref)])
    if (not np.isfinite(x).all() or np.min(x) < -32768 or np.max(x) > 32767 or
            not np.array_equal(x, np.rint(x))):
        raise ValueError("not signed PCM")
    return x.astype(np.int16).tobytes()


def evaluate(exe, mic, ref):
    p = subprocess.run([exe], input=packed(mic, ref), capture_output=True,
                       timeout=30, check=True)
    size, worst, rebuilds, total = map(int, p.stderr.split())
    out = np.frombuffer(p.stdout, np.float64).reshape(400, 160)
    error = np.max(abs(out-sparse(mic, ref)))
    expected = 400*320*320+(390-rebuilds)*320*320+rebuilds*320*1600
    if (not np.isfinite(out).all() or error > 1e-7 or size > 16384 or
            worst != 614400 or total != expected):
        raise ValueError((error, size, worst, rebuilds, total, expected))
    return out, dict(error=error, size=size, worst=worst, rebuilds=rebuilds, products=total)


def check(exe):
    r = np.random.RandomState(56).randint(-32768, 32768, 64000)
    cases = dict(quiet=(r, r*0), collinear=(r*0+32767, r*0-32768), full=(r, r),
                 negative=(-np.rint(protocol.shift(r, 319)/2), r))
    mic = r.copy()
    mic[32000:] = protocol.shift(r, 240)[32000:]
    cases["switch"] = (mic, r)
    raw = packed(mic, r)
    for data, code in ((raw[:-1], 2), (raw+b"0", 4)):
        p = subprocess.run([exe], input=data, capture_output=True, timeout=30)
        if p.returncode != code or p.stderr:
            raise ValueError("input extent")
    for invalid in (np.nan, np.inf, -32769, 32768, 0.5):
        try:
            packed(np.full(64000, invalid), r)
        except ValueError:
            continue
        raise ValueError("input type")
    return {k: evaluate(exe, *v)[1] for k, v in cases.items()}


def difference(a, b):
    if isinstance(a, dict):
        if a.keys() != b.keys():
            raise ValueError("keys")
        return max(difference(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if len(a) != len(b):
            raise ValueError("length")
        return max(difference(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return abs(a-b)
    if a != b:
        raise ValueError((a, b))
    return 0.


def run(args):
    prior = protocol.evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    records = []

    def estimate(mic, ref):
        out, record = evaluate(args.exe, mic, ref)
        records.append(record)
        return out

    original = protocol.residuals
    try:
        protocol.residuals = estimate
        if args.validation:
            key = "evaluation"
            result = protocol.validation(args.program, args.paths, *args.validation)
        else:
            key = "extra" if args.extra else "development"
            result = protocol.development(args.program, args.paths, args.extra)
    finally:
        protocol.residuals = original
    delta = difference(prior[key], result)
    if not np.isfinite(delta) or delta > 1e-9:
        raise ValueError(("metric change", delta))
    result.update(records=records, max_delta=delta)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", type=Path, nargs=2)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--validation", type=Path, nargs=3)
    mode.add_argument("--extra", action="store_true")
    mode.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    print(json.dumps(check(args.exe) if args.audit else run(args), allow_nan=False))
