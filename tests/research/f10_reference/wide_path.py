"""FE-F10-52: isolate delay coverage in the frozen short-path protocol."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import short_path as protocol


def wide(mic, ref):
    m, r = (np.asarray(x, dtype=float) for x in (mic, ref))
    if any(x.shape != (64000,) or not np.isfinite(x).all() or
           np.max(abs(x)) > 32768 for x in (m, r)):
        raise ValueError("invalid PCM")
    y = m.copy()
    for i in range(1760, len(m), 160):
        history = r[max(0, i-1919):i]
        cross = np.correlate(history, m[i-1600:i], "valid")[::-1]
        sums = np.r_[0., np.cumsum(history**2)]
        power = (sums[1600:]-sums[:-1600])[::-1]
        gains = np.divide(cross, power, out=np.zeros_like(power), where=power > 0)
        lag = np.argmax(cross*gains)
        y[i:i+160] -= gains[lag]*r[i-lag:i+160-lag]
    return y.reshape(400, 160)


def boundaries():
    ref = np.random.RandomState(52).randint(-5000, 5000, 64000)
    for lag in (160, 240, 319, 320):
        mic = protocol.shift(ref, lag)
        out = wide(mic, ref)
        if (not out[12:].any()) != (lag <= 319):
            raise ValueError("lag coverage")
        altered = ref.copy()
        altered[32000:] = 0
        if out[:200].tobytes() != wide(mic, altered)[:200].tobytes():
            raise ValueError("noncausal estimate")
        if lag == 160 and out[11].any():
            raise ValueError("first full history")


def run(estimator):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", type=Path, nargs=2)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--extra", action="store_true")
    mode.add_argument("--validation", type=Path, nargs=3)
    args = parser.parse_args()
    if hashlib.sha256(Path(protocol.__file__).read_bytes()).hexdigest() != (
            "87b028be058b35c069108c4f76e7580b43f1c192f62f248a5e885f8eedd7504c"):
        raise ValueError("protocol drift")
    # Single-threaded CLI. Reuse every scoring and fixture function unchanged.
    original = protocol.residuals
    try:
        protocol.residuals = estimator
        if args.validation:
            result = protocol.validation(args.program, args.paths, *args.validation)
        else:
            result = protocol.development(args.program, args.paths, args.extra)
    finally:
        protocol.residuals = original
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    boundaries()
    run(wide)
