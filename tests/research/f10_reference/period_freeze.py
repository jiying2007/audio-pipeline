"""Separate post-gap adaptation effects from differences already in state."""
import hashlib
import json
import subprocess
import sys

import numpy as np

from repeat_gap import IDS, LENGTHS, RATE, REFERENCE, cases


def read(probe, data, n, code=0):
    p = subprocess.run([probe, str(n)], input=data, capture_output=True, timeout=45)
    if p.returncode != code or (code and p.stdout):
        raise ValueError("unexpected probe response")
    if not code:
        y = np.frombuffer(p.stdout, np.float32).reshape(5, 2, 50, 160)
        if not np.isfinite(y).all():
            raise ValueError("non-finite output")
        return y.astype(float)


def index(batch, field):
    doc = json.loads(REFERENCE.with_name(f"FE_F10_{batch}.results.json").read_text())
    rows = doc[field]["rows"]
    if len(rows) != 80:
        raise ValueError("baseline count")
    return {(r["case"], r["channel"], r["frames"]): r for r in rows}


def evaluate(probe, sanitized):
    for exe in (probe, sanitized):
        read(exe, b"", 4, 1)
        read(exe, bytes(255999), 1, 2)
        read(exe, bytes(256001), 1, 2)
    controls = [index("08", "stress"), index("105", "development"), index("107", "development")]
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0] - .5) * RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            data = np.column_stack((mic[region, ch].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype(np.int16).tobytes()
            for n in LENGTHS:
                key = case["case"], ch, n
                view, old, new = [c.pop(key) for c in controls]
                if hashlib.sha256(data).hexdigest() != view["input_sha256"]:
                    raise ValueError("input drift")
                y = read(probe, data, n)
                if key[:2] == (IDS[0], 0) and not np.array_equal(y, read(sanitized, data, n)):
                    raise ValueError("sanitizer mismatch")
                for label, i in (("single", 1), ("double", 3)):
                    first = [float(np.mean(y[j, 0, 0]**2)) for j in (i, i+1)]
                    row = dict(case=key[0], channel=ch, frames=n, schedule=label,
                               first_power=first, predict=first[1] < first[0])
                    for mode, k in (("normal", 0), ("frozen", 1)):
                        windows = {}
                        for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                            powers = [float(np.mean((y[j, k, a:b]-y[0, k, a:b])**2))
                                      for j in (i, i+1)]
                            if not k and powers != [r[label][name]["pause"] for r in (old, new)]:
                                raise ValueError("normal replay drift")
                            windows[name] = dict(energy=powers[0], period=powers[1])
                        v = windows["total"]
                        windows["direction"] = int(np.sign(v["period"]-v["energy"]))
                        row[mode] = windows
                    rows.append(row)
    if any(controls) or len(rows) != 160:
        raise ValueError("incomplete coverage")
    return dict(rows=rows)


if __name__ == "__main__":
    print(json.dumps(evaluate(*sys.argv[1:]), allow_nan=False))
