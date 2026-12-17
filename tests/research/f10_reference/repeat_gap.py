"""FE-F10-105. Paired schedules, same clean target and recovery windows."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from history import IDS, LENGTHS, RATE, REFERENCE, cases, deviation, guarded


def run(probe, data, n, code=0):
    p = subprocess.run([probe, str(n)], input=data, timeout=45, capture_output=True)
    if p.returncode != code or (code and p.stdout):
        raise ValueError("probe protocol")
    if not code:
        y = np.frombuffer(p.stdout, np.float32).reshape(5, 400, 160)
        if not np.isfinite(y).all() or np.any(y[:, :198] != y[0, :198]):
            raise ValueError("nonfinite output or earlier drift")
        return y.astype(float)


def groups(rows, key):
    summary = []
    for ch in (0, 1):
        for n in LENGTHS:
            values = [r[key]["total"]["delta_db"] for r in rows
                      if r["channel"] == ch and r["frames"] == n]
            if len(values) != 8 or None in values:
                raise ValueError("incomplete or undefined group")
            summary.append(dict(channel=ch, frames=n, best=min(values), worst=max(values),
                                met=bool(max(values) <= .3 and min(values) <= -1)))
    return summary


def evaluate(build, probe):
    run(probe, b"", 4, 1)
    run(probe, bytes(255999), 1, 2)
    run(probe, bytes(256001), 1, 2)
    record = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())
    hashes = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
              for r in record["stress"]["rows"]}
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0] - .5) * RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            data = np.column_stack((mic[region, ch].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype(np.int16).tobytes()
            target = guarded(build, data, "intact", 1, "energy")[0]
            for n in LENGTHS:
                if hashes.pop((case["case"], ch, n)) != hashlib.sha256(data).hexdigest():
                    raise ValueError("input changed")
                y = run(probe, data, n)
                for i, arm in enumerate(("intact", "zero", "pause")):
                    old = target if not i else guarded(build, data, arm, n, "energy")[0]
                    if not np.array_equal(old, y[i]):
                        raise ValueError("single-gap drift")
                row = dict(case=case["case"], channel=ch, frames=n)
                end = 200+n
                for key, i in (("single", 1), ("double", 3)):
                    row[key] = {name: deviation(target, y[i], y[i+1], slice(end+a, end+b))
                                for name, a, b in (("early", 0, 5), ("late", 5, 50),
                                                   ("total", 0, 50))}
                rows.append(row)
    if hashes or len(rows) != 80:
        raise ValueError("incomplete matrix")
    single, double = (groups(rows, name) for name in ("single", "double"))
    if not all(g["met"] for g in single):
        raise ValueError("single-gap reference failed")
    return dict(met=all(g["met"] for g in double), single=single, double=double, rows=rows)


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]), sys.argv[2]), allow_nan=False))
