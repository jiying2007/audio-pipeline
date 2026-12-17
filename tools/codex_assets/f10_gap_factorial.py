"""FE-F10-131. Isolate the two choices in the repeated known-gap experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests/research/f10_reference"))
from repeat_gap import IDS, LENGTHS, RATE, REFERENCE, cases, deviation, groups

ARMS = ("00", "10", "01", "11")


def run(probe, data, n, code=0):
    p = subprocess.run([probe, str(n)], input=data, timeout=45, capture_output=True)
    if p.returncode != code or p.stderr or (code and p.stdout):
        raise ValueError("probe protocol")
    if code:
        return
    y = np.frombuffer(p.stdout, np.float32).reshape(6, 400, 160)
    if not np.isfinite(y).all() or np.any(y[:, :198] != y[0, :198]):
        raise ValueError("output drift before first gap")
    end = 200+n
    if np.any(y[2:, :199] != y[2, :199]) or np.any(y[2:4, :end] != y[4:, :end]):
        raise ValueError("pre-intervention drift")
    if n >= 10 and np.any(y[2:4] != y[4:]):
        raise ValueError("second choice with insufficient history")
    return y.astype(float)


def locked(n, sha):
    raw = REFERENCE.with_name(f"FE_F10_{n}.results.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("evidence drift")
    return json.loads(raw)


def key(row):
    return row["case"], row["channel"], row["frames"]


def assess(probe, sanitized, dry):
    hashes = {key(r): r["input_sha256"] for r in locked("08",
              "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e")["stress"]["rows"]}
    controls = {arm: {key(r): r["double"] for r in locked(n, sha)["development"]["rows"]}
                for arm, n, sha in (("00", 107, "4c4a5337f5f872f9a35ab6799afa17f4b62b1a39904d301c10d2de3382f4e03f"),
                                    ("11", 128, "a2f03d647a6b1f2a01dcc29b7c67bf5e10ae908cb2b39aa4eb97a93f7f19b372"))}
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
    if loss.sum() != 13:
        raise ValueError("unexpected regression set")
    matrix = [[int(np.sum(loss & (first > base if i else first <= base)
                          & (second > base if j else second <= base))) for j in range(2)] for i in range(2)]
    return dict(met=matrix[1][0]*2 > int(loss.sum()), matrix=matrix,
                groups={a: groups(rows, a) for a in ARMS}, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("sanitized", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(assess(args.probe, args.sanitized, args.dry_run), allow_nan=False))
