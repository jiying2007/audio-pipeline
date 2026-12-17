"""FE-F10-GAP-STRESS-08. Correlated development views only."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from recovery import RATE, cases, trace

IDS = (3, 4, 7, 8, 11, 12, 15, 16)
LENGTHS = (1, 2, 3, 10, 100)
REFERENCE = (Path(__file__).resolve().parents[3] / "docs/research/frontend-evolution-v1"
             / "FE_F10_06_07.results.json")


def check_previous(rows):
    previous = json.loads(REFERENCE.read_text(encoding="utf-8"))["cadence"]["nlms"]["rows"]
    controls = [r for r in rows if r["channel"] == 0 and r["frames"] == 10]
    if [r["case"] for r in previous] != list(IDS) or [r["case"] for r in controls] != list(IDS):
        raise ValueError("missing CADENCE-07 controls")
    for old, new in zip(previous, controls):
        delta = new["total"]["delta_db"]
        if delta is None or not np.isclose(delta, old["delta_db"], rtol=0, atol=1e-10):
            raise ValueError("CADENCE-07 control mismatch")


def deviation(target, zero, pause, region):
    a, b = (np.mean((arm[region] - target[region])**2) for arm in (zero, pause))
    return dict(zero=a, pause=b, delta_db=10*np.log10(b/a) if min(a, b) > 0 else None)


def experiment(build):
    if "AP_AEC_BACKEND:STRING=NLMS" not in (build / "CMakeCache.txt").read_text().splitlines():
        raise ValueError("STRESS-08 requires NLMS")
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-0.5)*RATE)
        region = slice(start, start + 64000)
        for channel in (0, 1):
            data = np.column_stack((mic[region, channel].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype(np.int16).tobytes()
            target, initial = trace(build, "intact", data)
            for length in LENGTHS:
                end = 200 + length
                zero, baseline = trace(build, "zero", data, length=length)
                pause, candidate = trace(build, "pause", data, True, length)
                for observed, expected in ((zero, target), (pause, target),
                                           (baseline, initial), (candidate, initial)):
                    if not np.array_equal(observed[:200], expected[:200]):
                        raise ValueError("pre-gap mismatch")
                if not np.array_equal(candidate[end:, 3], baseline[end:, 3]):
                    raise ValueError("recovery cadence mismatch")
                row = dict(case=case["case"], channel=channel, frames=length,
                           input_sha256=hashlib.sha256(data).hexdigest())
                for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                    row[name] = deviation(target, zero, pause, slice(end+a, end+b))
                rows.append(row)
    check_previous(rows)
    groups = []
    for ch in (0, 1):
        for length in LENGTHS:
            selected = [r for r in rows if r["channel"] == ch and r["frames"] == length]
            if sorted(r["case"] for r in selected) != list(IDS):
                raise ValueError("missing or repeated case")
            values = [r["total"]["delta_db"] for r in selected]
            met = None not in values and max(values) <= 0.3 and min(values) <= -1
            groups.append(dict(channel=ch, frames=length, met=bool(met)))
    return dict(rows=rows, groups=groups, met=all(g["met"] for g in groups))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    print(json.dumps(experiment(parser.parse_args().build.resolve()), allow_nan=False, sort_keys=True))
