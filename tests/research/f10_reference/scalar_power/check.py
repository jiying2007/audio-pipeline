"""Compare raw double residuals and path rebuild counts across power layouts."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


def check(directory):
    rng = np.random.RandomState(60)
    r, x = rng.randint(-32768, 32768, (2, 64000))
    delayed = np.pad(r, (319, 0))[:64000]
    impulse = np.zeros_like(r)
    impulse[::3200] = -32768
    cases = dict(silent=(x, 0*r), full=(0*x-32768, 0*r+32767),
                 switch=(np.where(np.arange(len(r)) < 32000, r, delayed), r),
                 two=((r-delayed)//2, r), random=(x, r), edges=(np.roll(impulse, 160), impulse))
    results = {}
    for name, (mic, ref) in cases.items():
        data = np.column_stack([v.reshape(-1, 160) for v in (mic, ref)]).astype(np.int16)
        original, scalar = [subprocess.run([directory/exe], input=data.tobytes(),
                            capture_output=True, check=True, timeout=45)
                            for exe in ("original_power", "scalar_power")]
        a, b = [list(map(int, p.stderr.split())) for p in (original, scalar)]
        if (a[0]-b[0] != 2560 or a[1:] != b[1:] or original.stdout != scalar.stdout
                or len(scalar.stdout) != 64000*8 or
                not np.isfinite(np.frombuffer(scalar.stdout, np.float64)).all()):
            raise ValueError(name)
        results[name] = dict(sha256=hashlib.sha256(scalar.stdout).hexdigest(), counts=b)
    return results


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1]))))
