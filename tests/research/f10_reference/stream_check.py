"""FE-F10-57: compare a single C stream to the frozen separate processes."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from rolling_path import difference, packed, protocol, sparse


def run(args):
    source = protocol.evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    binaries = dict(zip(args.paths, args.streams))
    errors = np.zeros(5)
    calls = 0
    old_apply, old_estimator, old_peak = protocol.apply, protocol.residuals, protocol.candidate
    dtype = np.dtype([("samples", "=f4", (4, 160)), ("residual", "=f8", 160), ("on", "=f8")])

    def compare(program, path, profile, mic, ref, v):
        nonlocal calls
        peak = []

        def observe(*params):
            result = old_peak(*params)
            peak.append(result[0][:, :160])
            return result

        try:
            protocol.candidate = observe
            base, parent, out, count = old_apply(program, path, profile, mic, ref, v)
        finally:
            protocol.candidate = old_peak
        p = subprocess.run([binaries[path], profile], input=packed(mic, ref),
                           capture_output=True, check=True, timeout=40)
        result = np.frombuffer(p.stdout, dtype=dtype).reshape(400)
        if p.stderr or not np.array_equal(result["on"], np.any(out != parent, axis=1)):
            raise ValueError("activation mismatch")
        expected = np.stack([base, peak[0], parent, out], axis=1)
        delta = np.max(abs(result["samples"].astype(float)-expected), axis=(0, 2))
        diff = np.r_[delta, np.max(abs(result["residual"]-v))]
        if not np.isfinite(diff).all() or np.max(diff) > 1e-7:
            raise ValueError(diff)
        errors[:] = np.maximum(errors, diff)
        calls += 1
        normal, _, limited, changed = result["samples"].transpose(1, 0, 2)
        if np.any((changed.astype(float)**2).sum(1) > (normal.astype(float)**2).sum(1)*10**.03):
            raise ValueError("power")
        return normal, limited, changed, count

    try:
        protocol.apply, protocol.residuals = compare, sparse
        if args.validation:
            key = "evaluation"
            result = protocol.validation(args.program, args.paths, *args.validation)
        else:
            key = "extra" if args.extra else "development"
            result = protocol.development(args.program, args.paths, args.extra)
    finally:
        protocol.apply, protocol.residuals = old_apply, old_estimator
    delta = difference(source[key], result)
    if not np.isfinite(delta) or delta > 1e-9:
        raise ValueError(delta)
    return dict(max_error=errors.tolist(), calls=calls, metric_delta=delta, **result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("streams", type=Path, nargs=2)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", type=Path, nargs=2)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--validation", type=Path, nargs=3)
    mode.add_argument("--extra", action="store_true")
    mode.add_argument("--isolation", action="store_true")
    args = parser.parse_args()
    if args.isolation:
        for exe in args.streams:
            subprocess.run([exe, "isolation"], check=True, timeout=120)
            for n in (1, 256000-1, 256000+1):
                p = subprocess.run([exe, "call"], input=bytes(n), capture_output=True, timeout=30)
                if p.returncode != (10 if n > 256000 else 3) or p.stderr:
                    raise ValueError("bad length accepted")
        print(json.dumps(dict(streams=2, frames=7600, reset=64, extent_cases=6)))
    else:
        print(json.dumps(run(args), allow_nan=False))
