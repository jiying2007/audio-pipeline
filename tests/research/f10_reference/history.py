"""HISTORY-09. Compare against frozen STRESS-08 development views."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from stress import IDS, LENGTHS, RATE, REFERENCE, cases, deviation, trace


RECOVERY = ("recover", "deficit", "bounded", "predict")
PARTIAL = ("weighted", "paired", "energy", *RECOVERY)


def guarded(build, data, arm, length, variant="history"):
    p = subprocess.run([str(build / ("f10_" + variant)), arm, str(length)], input=data,
                       capture_output=True, timeout=45, check=True)
    y = np.frombuffer(p.stdout, np.float32).reshape(400, 160).astype(float)
    stats = np.frombuffer(p.stderr, np.float64).reshape(400, 5)
    if not (np.isfinite(y).all() and np.isfinite(stats).all()):
        raise ValueError("nonfinite history probe")
    return y, stats


def checked(build, data, arm, length, variant="history"):
    y, stats = guarded(build, data, arm, length, variant)
    prev, before = trace(build, arm, data, True, length)
    end = 200 + length
    limit = end if arm == "pause" else 400
    if variant in RECOVERY:
        energy, stats15 = guarded(build, data, arm, length, "energy")
        if (not np.array_equal(y[:limit], energy[:limit]) or
                not np.array_equal(stats[:limit], stats15[:limit])):
            raise ValueError("unexpected difference before recovery")
    if variant in PARTIAL and arm == "pause":
        limit = 200
    if (not np.array_equal(y[:limit], prev[:limit]) or
            not np.array_equal(stats[:limit], before[:limit])):
        raise ValueError("unexpected control difference")
    if arm == "pause":
        calls = before[:, 3].copy()
        if not np.all(calls[end:end+5] == 80):
            raise ValueError("unexpected baseline stride")
        # 48 ms at 16 kHz. With stride two, update first at sample 768.
        if variant == "history":
            calls[end:end+5] = [0, 0, 0, 0, 17]
        elif variant in PARTIAL:
            calls[200:min(205, end)] = [80, 80, 80, 80, 63][:length]
            if np.any(stats[205:end, 1]):
                raise ValueError("changed weights without valid history")
        if not np.array_equal(calls, stats[:, 3]):
            raise ValueError("unexpected recovery update count")
    return y, prev


def experiment(build, variant="history"):
    record = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())
    controls = {(r["case"], r["channel"], r["frames"]): r for r in record["stress"]["rows"]}
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0] - 0.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            data = np.column_stack((mic[region, ch].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype(np.int16).tobytes()
            target, _ = checked(build, data, "intact", 1, variant)
            for length in LENGTHS:
                old = controls.pop((case["case"], ch, length))
                if hashlib.sha256(data).hexdigest() != old["input_sha256"]:
                    raise ValueError("changed input")
                end = 200 + length
                zero, _ = checked(build, data, "zero", length, variant)
                pause, prev = checked(build, data, "pause", length, variant)
                row = dict(case=case["case"], channel=ch, frames=length)
                if variant in RECOVERY:
                    row["gap"] = deviation(target, zero, pause, slice(200, end))
                for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                    window = slice(end+a, end+b)
                    if deviation(target, zero, prev, window) != old[name]:
                        raise ValueError("STRESS-08 mismatch")
                    row[name] = deviation(target, zero, pause, window)
                row["vs_previous_db"] = deviation(target, prev, pause, slice(end, end+50))["delta_db"]
                rows.append(row)
    if controls or len(rows) != 80:
        raise ValueError("incomplete comparison")
    groups = []
    for ch in (0, 1):
        for length in LENGTHS:
            values = [r["total"]["delta_db"] for r in rows
                      if r["channel"] == ch and r["frames"] == length]
            met = len(values) == 8 and None not in values and max(values) <= 0.3 and min(values) <= -1
            groups.append(dict(channel=ch, frames=length, met=bool(met)))
    return dict(rows=rows, groups=groups, met=all(g["met"] for g in groups))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("--variant", choices=("history", "limited", *PARTIAL), default="history")
    args = parser.parse_args()
    print(json.dumps(experiment(args.build.resolve(), args.variant), allow_nan=False, sort_keys=True))
