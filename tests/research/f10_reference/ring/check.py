"""Differential sync check including the missing interpolation guard."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def run(folder):
    def read(name):
        p = subprocess.run([folder/name], capture_output=True, check=True, timeout=30)
        if p.stderr or not p.stdout:
            raise ValueError("unexpected output")
        return p.stdout

    base, compact, short = map(read, ("baseline", "compact", "missing"))
    if compact != base or len(short) != len(base) or short == base:
        raise ValueError("sync differential or negative control failed")
    # Last observation: delay 4800, drift +0.75. Only sample 0 needs age 4961.
    last = len(base)-160*4-8
    if base[:last] == short[:last] and base[last+4:] == short[last+4:]:
        exact = True
    else:
        exact = False
    if base[last:last+4] == short[last:last+4]:
        raise ValueError("missing guard at maximum delay went undetected")
    return dict(bytes=len(base), sha256=hashlib.sha256(base).hexdigest(),
                changed_bytes=sum(x != y for x, y in zip(base, short)),
                last_only=exact)


if __name__ == "__main__":
    print(json.dumps({folder: run(Path(folder)) for folder in sys.argv[1:]}))
