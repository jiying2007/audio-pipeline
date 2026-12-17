"""FE-F10-182. Attribute repeated erasure differences to each recovery."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_gap_factorial import ARMS, IDS, LENGTHS, RATE, cases, deviation, groups, key, locked, run


def assess(probe, sanitized, dry):
    hashes = {key(r): r["input_sha256"] for r in locked("08",
              "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e")["stress"]["rows"]}
    controls = {arm: {key(r): r["double"] for r in locked(n, sha)["development"]["rows"]}
                for arm, n, sha in (("00", 136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"),
                                    ("11", 181, "743ae5194dc59a927ce45e86b71a9bc938403c4d9ba297e7cca236878065a54e"))}
    if dry:
        return dict(inputs=len(hashes), controls=list(controls))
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
                end = 200+n
                row = dict(case=case["case"], channel=ch, frames=n)
                if hashes.pop(key(row)) != hashlib.sha256(data).hexdigest():
                    raise ValueError("input changed")
                y = run(probe, data, n)
                if case["case"] == IDS[0] and ch == 0:
                    if not np.array_equal(y, run(sanitized, data, n)):
                        raise ValueError("sanitizer drift")
                    changed = x.copy()
                    changed[198, 160:] = 123
                    changed[200:end, 160:] = -123
                    changed[end+1:] = 0
                    if not np.array_equal(y[1:, :end+1], run(probe, changed.tobytes(), n)[1:, :end+1]):
                        raise ValueError("masked or future input dependence")
                for arm, z in zip(ARMS, y[2:]):
                    row[arm] = {name: deviation(y[0], y[1], z, slice(end+a, end+b))
                                for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50))}
                    if arm in controls:
                        expected = controls[arm].pop(key(row))
                        if any(value != expected[name] for name, value in row[arm].items()):
                            raise ValueError("prior score drift")
                rows.append(row)
    if hashes or any(controls.values()) or len(rows) != 80:
        raise ValueError("missing record")
    base, first, second, both = np.array([[r[a]["total"]["delta_db"] for r in rows] for a in ARMS])
    loss = both > base
    if loss.sum() != 31:
        raise ValueError("unexpected regression set")
    matrix = [[int(np.sum(loss & (first > base if i else first <= base)
                          & (second > base if j else second <= base))) for j in range(2)] for i in range(2)]
    i, = [i for i, row in enumerate(rows) if key(row) == (4, 1, 2)]
    if both[i] <= base[i]:
        raise ValueError("expected decline")
    return dict(met=bool(2*(first[i]-base[i]) > both[i]-base[i]), matrix=matrix,
                groups={a: groups(rows, a) for a in ARMS}, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("sanitized", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(assess(args.probe, args.sanitized, args.dry_run), allow_nan=False))
