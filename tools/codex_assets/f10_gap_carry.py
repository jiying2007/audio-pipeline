"""FE-F10-132. Transfer NLMS state components immediately before the second gap."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_factorial import IDS, LENGTHS, RATE, cases, deviation, groups, key, locked

MASKS = ("base", "H", "W", "HW", "P", "HP", "WP", "HWP")


def run(probe, data, n, code=0):
    p = subprocess.run([probe, str(n)], input=data, capture_output=True, timeout=45)
    if p.returncode != code or p.stderr or (code and p.stdout):
        raise ValueError("probe protocol")
    if code:
        return
    y = np.frombuffer(p.stdout, np.float32).reshape(11, 400, 160)
    if not np.isfinite(y).all() or np.any(y[:, :198] != y[0, :198]):
        raise ValueError("invalid prefix")
    if np.any(y[4:, :200] != y[2, :200]) or not np.array_equal(y[10, 200:], y[3, 200:]):
        raise ValueError("state exchange failed")
    return y.astype(float)


def assess(probe, sanitized, dry):
    hashes = {key(r): r["input_sha256"] for r in locked("08",
              "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e")["stress"]["rows"]}
    frozen = {key(r): r for r in locked(131, "a3ae9bca31cb002340af377d6775ac2e84c96c97ec1e960b2d676cffc9558dd1")["development"]["rows"]}
    if dry:
        return dict(views=len(frozen), masks=MASKS)
    for exe in (probe, sanitized):
        run(exe, b"", 4, 1)
        run(exe, bytes(255999), 2, 2)
        run(exe, bytes(256001), 2, 2)
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            x = np.column_stack((mic[region, ch].reshape(400, 160),
                                 ref[region].reshape(400, 160))).astype(np.int16)
            data = x.tobytes()
            for n in LENGTHS:
                row = dict(case=case["case"], channel=ch, frames=n)
                old = frozen.pop(key(row))
                if hashes.pop(key(row)) != hashlib.sha256(data).hexdigest():
                    raise ValueError("input changed")
                end = 200+n
                y = run(probe, data, n)
                if case["case"] == IDS[0] and ch == 0:
                    if not np.array_equal(y, run(sanitized, data, n)):
                        raise ValueError("sanitizer drift")
                    changed = x.copy()
                    changed[198, 160:] = 123
                    changed[200:end, 160:] = -123
                    changed[end+1:] = 0
                    if not np.array_equal(y[1:, :end+1], run(probe, changed.tobytes(), n)[1:, :end+1]):
                        raise ValueError("hidden input or future dependency")
                for name, i in zip(MASKS, (2, 4, 5, 6, 7, 8, 9, 10)):
                    row[name] = {k: deviation(y[0], y[1], y[i], slice(end+a, end+b))
                                 for k, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50))}
                if row["base"] != old["00"] or row["HWP"] != old["10"]:
                    raise ValueError("baseline drift")
                rows.append(row)
    if hashes or frozen or len(rows) != 80:
        raise ValueError("coverage")
    values = np.array([[r[k]["total"]["delta_db"] for r in rows] for k in MASKS])
    loss = values[-1] > values[0]
    if loss.sum() != 12:
        raise ValueError("regression set changed")
    isolated = loss & (values[1] > values[0]) & (values[2] <= values[0]) & (values[4] <= values[0])
    return dict(met=bool(isolated.sum() > 6), history_only=int(isolated.sum()),
                groups={k: groups(rows, k) for k in MASKS}, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("sanitized", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(assess(args.probe, args.sanitized, args.dry_run), allow_nan=False))
