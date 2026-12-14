"""SYNC-13. Fail closed on either missed route changes or false corrections."""
import argparse
import json
from pathlib import Path
import subprocess

from sync_bench import ARMS, read, totals
from verify_change import verify

BASE = Path(__file__).resolve().parents[3] / "docs/research/frontend-evolution-v1/FE_F10_12.results.json"


def route_controls(folder):
    original = verify(folder / "f10_change")
    previous = verify(folder / "f10_confirm_change")
    if not all(row["met"] for row in original):
        raise ValueError("baseline failed known route")
    if [row["met"] for row in previous] != [True, True, True, False]:
        raise ValueError("lost interference counterexample")
    return dict(original=original, previous=previous)


def compare(normal, candidate):
    verdict = {}
    for arm in ARMS:
        a, b = normal[arm], candidate[arm]
        if [x[5] for x in a] != [x[5] for x in b]:
            raise ValueError("render signature mismatch")
        slips, jumps, _ = totals(b)
        old_slips, old_jumps, _ = totals(a)
        verdict[arm] = slips <= old_slips and jumps <= old_jumps
        if arm in ("front", "far"):
            verdict[arm] &= jumps == 0
    return verdict


def experiment(mdf, nlms):
    stored = json.loads(BASE.read_text(encoding="utf-8"))
    old = stored["baseline"]
    if all(compare(old, stored["confirm"]).values()):
        raise ValueError("previous candidate wrongly accepted")
    result = {}
    for name, folder in (("MDF", mdf), ("NLMS", nlms)):
        if "AP_AEC_BACKEND:STRING=" + name not in (folder / "CMakeCache.txt").read_text().splitlines():
            raise ValueError("unexpected backend")
        result[name] = route_controls(folder)
    for arm in ARMS:
        if read(mdf / "f10_sync_bench", arm) != old[arm]:
            raise ValueError("front-end baseline drift: " + arm)
    met = True
    for name, folder in (("MDF", mdf), ("NLMS", nlms)):
        row = result[name]
        for suffix in ("drift", "time"):
            proc = subprocess.run([str(folder / ("f10_coherent_" + suffix))],
                                  capture_output=True, timeout=90)
            row[suffix] = proc.returncode
            met &= proc.returncode == 0
        row["candidate"] = verify(folder / "f10_coherent_change")
        met &= all(item["met"] for item in row["candidate"])
    result["front"] = {arm: read(mdf / "f10_coherent", arm) for arm in ARMS}
    result["gates"] = compare(old, result["front"])
    result["met"] = met and all(result["gates"].values())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mdf", type=Path)
    parser.add_argument("nlms", type=Path)
    args = parser.parse_args()
    evidence = experiment(args.mdf.resolve(), args.nlms.resolve())
    print(json.dumps(evidence, allow_nan=False))
    raise SystemExit(0 if evidence["met"] else 1)
