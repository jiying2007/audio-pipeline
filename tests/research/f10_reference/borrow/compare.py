"""Compare the full F10-60 and F10-61 probe streams on raw S16 inputs."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


def check(before, after):
    r, x = np.random.RandomState(61).randint(-32768, 32768, (2, 64000))
    delayed = np.pad(r, (319, 0))[:64000]
    cases = dict(silent=(x, 0*r), full=(0*x-32768, 0*r+32767),
                 switch=(np.where(np.arange(len(r)) < 32000, r, delayed), r),
                 two=((r-delayed)//2, r), random=(x, r))
    results = {}
    for name, (mic, ref) in cases.items():
        data = np.column_stack([v.reshape(-1, 160) for v in (mic, ref)]).astype(np.int16)
        outputs = [subprocess.run([exe, "call"], input=data.tobytes(), capture_output=True,
                                  check=True, timeout=45) for exe in (before, after)]
        if (any(p.stderr or len(p.stdout) != 400*3848 for p in outputs)
                or outputs[0].stdout != outputs[1].stdout):
            raise ValueError(name)
        results[name] = hashlib.sha256(outputs[1].stdout).hexdigest()
    return results


if __name__ == "__main__":
    print(json.dumps(check(*map(Path, sys.argv[1:]))))
