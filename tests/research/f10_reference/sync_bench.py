"""Reproduce SYNC-12 and the independently gated SYNC-12-U comparisons."""
import argparse
import json
from pathlib import Path
import subprocess

ARMS = ("front", "far", "near", "broad", "aligned", "no_drift")


def read(exe, arm):
    output = subprocess.check_output([str(exe), arm], text=True, timeout=180)
    rows = []
    for line in output.splitlines():
        second, slips, jumps, resets, delay, rms = line.split()
        rows.append([int(second), int(slips), int(jumps), int(resets), int(delay), float(rms)])
    if [row[0] for row in rows] != list(range(100, 1001, 100)):
        raise ValueError("missing interval")
    return rows


def totals(rows):
    return [sum(row[i] for row in rows) for i in (1, 2, 3)]


def run(base, split, variant="unique"):
    normal = base / "f10_sync_bench"
    original = {"full": read(normal, "full")}
    if totals(original["full"]) != [895, 30, 30]:
        raise ValueError("SYNC-12 baseline changed")
    original["front"] = read(normal, "front")
    for before, after in zip(original["full"], original["front"]):
        if before[:3] + before[4:] != after[:3] + after[4:]:
            raise ValueError("stage isolation failed")
    for arm in ARMS[1:]:
        original[arm] = read(normal, arm)
    if not split:
        return dict(original=original)
    for arm in ARMS:
        if read(split / "f10_sync_bench", arm) != original[arm]:
            raise ValueError("split build drift: " + arm)
    candidate = {}
    met = True
    for arm in ARMS:
        rows = read(split / ("f10_" + variant), arm)
        candidate[arm] = rows
        slips, jumps, _ = totals(rows)
        old_slips, old_jumps, _ = totals(original[arm])
        met &= slips <= old_slips and jumps <= old_jumps
        if arm in ("front", "far"):
            met &= jumps == 0
    return dict(original=original, candidate=candidate, synthetic_gate=met)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--split", type=Path)
    parser.add_argument("--variant", choices=("unique", "confirm"), default="unique")
    args = parser.parse_args()
    print(json.dumps(run(args.base, args.split, args.variant), allow_nan=False))
