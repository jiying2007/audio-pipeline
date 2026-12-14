"""Check both ENERGY schedules against original isolated processes."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from history import IDS, LENGTHS, RATE, REFERENCE, cases, guarded


def assess(build, probe):
    ref08 = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())
    hashes = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
              for r in ref08["stress"]["rows"]}
    for args, payload, code in [(("AB", "4"), b"", 1), (("BA", "1"), b"x", 2),
                                (("AB", "1"), bytes(512001), 2)]:
        p = subprocess.run([probe, *args], input=payload, capture_output=True, timeout=45)
        if p.returncode != code or p.stdout:
            raise ValueError("invalid input accepted")
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0] - .5) * RATE)
        region = slice(start, start + 64000)
        data = [np.column_stack((mic[region, ch].reshape(-1, 160),
                                 ref[region].reshape(-1, 160))).astype(np.int16).tobytes()
                for ch in (0, 1)]
        for ch in (0, 1):
            a, b = data[ch], data[1-ch]
            clean = guarded(build, b, "intact", 1, "energy")[0]
            for n in LENGTHS:
                if hashes.pop((case["case"], ch, n)) != hashlib.sha256(a).hexdigest():
                    raise ValueError("input changed")
                gap = guarded(build, a, "pause", n, "energy")[0]
                expected = np.stack([gap, clean], axis=1).astype(np.float32)
                for order in ("AB", "BA"):
                    p = subprocess.run([probe, order, str(n)], input=a+b,
                                       capture_output=True, timeout=45, check=True)
                    y = np.frombuffer(p.stdout, np.float32).reshape(expected.shape)
                    diff = y.view(np.uint32) != expected.view(np.uint32)
                    if not np.isfinite(y).all() or diff[:200].any():
                        raise ValueError("invalid output or pre-gap drift")
                    rows.append(dict(case=case["case"], channel=ch, frames=n, order=order,
                                     changed=diff.sum(axis=(0, 2)).tolist(),
                                     first=int(np.where(diff)[0][0]) if diff.any() else None,
                                     peak=float(np.abs(y-expected).max())))
    if hashes or len(rows) != 160:
        raise ValueError("incomplete matrix")
    return dict(met=all(r["first"] is None for r in rows), rows=rows)


if __name__ == "__main__":
    print(json.dumps(assess(Path(sys.argv[1]), sys.argv[2]), allow_nan=False))
