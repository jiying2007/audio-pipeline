"""FE-F10-184. Separate carry through filtering from lag selection."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_factorial import IDS, LENGTHS, RATE, cases, deviation, groups, key, locked

MASKS = ("base", "HWP", "F", "M", "H")


def run(exe, data, n, code=0):
    result = subprocess.run([exe, str(n)], input=data, timeout=45, capture_output=True)
    if result.returncode != code or (code and (result.stdout or result.stderr)):
        raise ValueError("protocol")
    if code:
        return
    y = np.frombuffer(result.stdout, "=f4").reshape(7, 400, 160)
    log = dict.fromkeys(MASKS)
    for line in result.stderr.decode().splitlines():
        arm, period, gain = line.split()
        if not 2 <= int(arm) <= 6 or not 80 <= int(period) <= 768-160*n-80:
            raise ValueError("unexpected period")
        name = MASKS[int(arm)-2]
        if log[name] or not 0 < float.fromhex(gain) <= 1:
            raise ValueError("gain")
        log[name] = [int(period), float.fromhex(gain)]
    if not np.isfinite(y).all() or np.any(y[:, :198] != y[0, :198]) or np.any(y[4:, :200] != y[2, :200]):
        raise ValueError("prefix")
    end = 200+n if n <= 3 else 400
    if (not np.array_equal(y[2, :end], y[5, :end]) or not np.array_equal(y[4, :end], y[6, :end])
            or log["base"] != log["F"] or log["M"] != log["H"] or log["HWP"] != log["H"]):
        raise ValueError("history path mismatch")
    return y.astype(float), log


def assess(probe, sanitized, dry):
    hashes = {key(r): r["input_sha256"] for r in locked("08",
              "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e")["stress"]["rows"]}
    frozen = {key(r): r for r in locked(183, "3fc6b9d3d8a2ea6d2d994fc96001c2623ea243f7dbd087380e8991bfeb98cef2")["development"]["rows"]}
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
                y, row["selected"] = run(probe, data, n)
                if case["case"] == IDS[0] and ch == 0:
                    z, info = run(sanitized, data, n)
                    if info != row["selected"] or not np.array_equal(y, z):
                        raise ValueError("sanitizer drift")
                    changed = x.copy()
                    changed[198, 160:] = 123
                    changed[200:end, 160:] = -123
                    changed[end+1:] = 0
                    z, info = run(probe, changed.tobytes(), n)
                    if info != row["selected"] or not np.array_equal(y[1:, :end+1], z[1:, :end+1]):
                        raise ValueError("hidden input or future dependency")
                for name, i in zip(MASKS, range(2, 7)):
                    row[name] = {k: deviation(y[0], y[1], y[i], slice(end+a, end+b))
                                 for k, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50))}
                if any(row[m] != old[m] for m in ("base", "HWP", "H")):
                    raise ValueError("baseline drift")
                rows.append(row)
    if hashes or frozen or len(rows) != 80:
        raise ValueError("coverage")
    target, = [r for r in rows if key(r) == (4, 1, 2)]
    changes = {m: target[m]["total"]["delta_db"]-target["base"]["total"]["delta_db"] for m in MASKS}
    return dict(met=bool(changes["M"] > changes["H"]/2 > changes["F"]), target=changes,
                changed=sum(r["selected"]["base"] != r["selected"]["M"] for r in rows),
                groups={m: groups(rows, m) for m in MASKS}, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("sanitized", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(assess(args.probe, args.sanitized, args.dry_run), allow_nan=False))
