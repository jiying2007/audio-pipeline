"""FE-F10-81: native probe equivalence on wrap, bypass, and PCM extremes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np


def run(programs):
    rng = np.random.RandomState(81)
    header = np.zeros(161, dtype="=f4").tobytes()+np.array([1e7, 5e6], dtype="=f8").tobytes()
    data = bytearray(header)
    for i in range(2020):
        x = rng.randint(-32768, 32768, (160, 2))
        phase = i % 505
        if phase < 101:
            x[:, 0] = np.resize([32767, 0, -32767, 0], 160)
            x[:, 1] = -x[:, 0]
        elif phase < 202:
            x[:] = [-32768, 32767]
        elif phase < 303:
            x[:, 1] = x[:, 0]
        elif phase < 310:
            x[:] = 0
        data.append(int(phase not in (0, 1, 302, 303, 504)))
        data.extend(x.astype("=f4").tobytes())
    reference = None
    for exe in programs:
        subprocess.run([exe, "check"], check=True, timeout=30)
        p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=60)
        out = np.frombuffer(p.stdout, dtype="=f4").reshape(2020, 161)
        if p.stderr or not np.isfinite(out).all() or not np.isin(out[:, -1], [0, 1, 2]).all():
            raise ValueError("invalid trace")
        if reference is not None and reference != p.stdout:
            raise ValueError("candidate drift")
        reference = p.stdout
        for invalid in (b"\x01", b"\x02"+bytes(1280)):
            bad = subprocess.run([exe], input=header+invalid, capture_output=True, timeout=10)
            if bad.returncode != (12 if len(invalid) == 1 else 13) or bad.stdout or bad.stderr:
                raise ValueError("invalid transport accepted")
    return dict(frames=2020, sha256=hashlib.sha256(data).hexdigest(),
                output=hashlib.sha256(reference).hexdigest(), met=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", nargs=3, type=Path)
    print(json.dumps(run(parser.parse_args().programs)))
