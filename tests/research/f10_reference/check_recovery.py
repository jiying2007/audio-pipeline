"""GAP-26. Private single-gap probe checks for Release and sanitizer builds."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from history import LENGTHS, RECOVERY, checked, guarded


def verify(build, variant):
    if "AP_AEC_BACKEND:STRING=NLMS" not in (build/"CMakeCache.txt").read_text().splitlines():
        raise ValueError("requires NLMS")
    rng = np.random.RandomState(26)
    samples = rng.randint(-8192, 8192, (400, 320)).astype(np.int16)
    data = samples.tobytes()
    for length, raw, rc in (("1", b"", 3), ("3", data[:-1], 3), ("1", data+b"x", 6),
                            ("0", data, 1), ("99", data, 1)):
        p = subprocess.run([build/("f10_"+variant), "pause", length], input=raw,
                           timeout=45, capture_output=True)
        if p.returncode != rc or len(p.stderr) != len(p.stdout)//640*40:
            raise ValueError("unexpected probe rejection")
    results = []
    checked(build, data, "intact", 1, variant)
    for n in LENGTHS:
        checked(build, data, "zero", n, variant)
        candidate, _ = checked(build, data, "pause", n, variant)
        if variant == "predict":
            masked = samples.copy()
            masked[200:200+n, 160:] = 1234
            replay, _ = guarded(build, masked.tobytes(), "pause", n, variant)
            if not np.array_equal(candidate, replay):
                raise ValueError("read missing reference")
            masked[201+n:] = 0
            replay, _ = guarded(build, masked.tobytes(), "pause", n, variant)
            if not np.array_equal(candidate[:201+n], replay[:201+n]):
                raise ValueError("read future frame")
        energy, _ = guarded(build, data, "pause", n, "energy")
        diff = np.flatnonzero(np.any(candidate != energy, axis=1))
        if not diff.size or not 200+n <= diff[0] <= 200+n+(0 if variant == "recover" else 4):
            raise ValueError("unexpected recovery onset")
        results.append(dict(gap=n, first=int(diff[0])))
    samples[:, 160:] = 0
    quiet = samples.tobytes()
    a, _ = guarded(build, quiet, "intact", 1, variant)
    b, _ = guarded(build, quiet, "pause", 1, variant)
    if not np.array_equal(a, b):
        raise ValueError("silent reference changed samples")
    return dict(onsets=results, rejected=5, silence=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--variant", choices=RECOVERY, default="recover")
    args = parser.parse_args()
    print(json.dumps(verify(args.build, args.variant), allow_nan=False))
