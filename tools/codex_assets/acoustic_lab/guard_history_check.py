"""Long synthetic comparison of two compiled guard implementations."""
import argparse
import json
from pathlib import Path

import numpy as np

from .echo_verify import execute


def check(old, new, emulator):
    rng = np.random.default_rng(731)
    n = 4096
    frames = rng.integers(-32768, 32768, (n, 4, 256), dtype=np.int16)
    # Exercise large outgoing powers, quiet floors and history wrap-around.
    for i in range(0, n-128, 128):
        frames[i:i+33, 0] = 0
        frames[i+34:i+68, 0] //= 8192
        frames[i+68:i+100, 0] = 0
        frames[i:i+96, 1] = 0
    prefix = [emulator] if emulator else []
    results = {}
    for mode, channels in (("baseline", 2), ("spatial", 4)):
        data = frames[:, :channels].astype("<i2").tobytes()
        out = [execute([*prefix, path / ("guard_run_"+mode)], data)[0].stdout
               for path in (old, new)]
        if any(len(x) != n*512 for x in out):
            raise ValueError("truncated guard output")
        a, b = [np.frombuffer(x, "<i2").astype(int) for x in out]
        results[mode] = dict(samples=len(a), mismatches=int(np.count_nonzero(a-b)),
                             max_error=int(abs(a-b).max()))
    print(json.dumps(results))
    if any(x["mismatches"] for x in results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("--emulator", type=Path)
    args = parser.parse_args()
    check(args.old, args.new, args.emulator)
