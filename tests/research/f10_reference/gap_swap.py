"""GAP-27. Counterfactual swaps, never a runtime recovery algorithm."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from history import IDS, LENGTHS, RATE, REFERENCE, cases, guarded


def probe(build, data, length):
    raw = subprocess.check_output([build/"f10_swap", str(length)], input=data, timeout=45)
    branches = np.frombuffer(raw, np.float32).reshape(2, 4, 50, 160).astype(float)
    if not np.isfinite(branches).all():
        raise ValueError("invalid experiment")
    if not np.array_equal(branches[1, 2].ravel()[768:], branches[1, 3].ravel()[768:]):
        raise ValueError("history did not drain")
    if not np.array_equal(branches[1, 0].ravel()[768:], branches[1, 1].ravel()[768:]):
        raise ValueError("unexpected persistent history effect")
    return branches


def test(build):
    x = np.random.RandomState(27).randint(-8192, 8192, (400, 320)).astype(np.int16)
    data = x.tobytes()
    for n, buf, expected in ((0, data, 1), (4, data, 1), (1, b"", 2),
                              (1, data[:-1], 2), (1, data+b"x", 2)):
        p = subprocess.run([build/"f10_swap", str(n)], input=buf, timeout=45, capture_output=True)
        if p.returncode != expected or p.stdout or p.stderr:
            raise ValueError("negative probe failure")
    intact, _ = guarded(build, data, "intact", 1, "energy")
    for n in LENGTHS:
        arms = probe(build, data, n)
        check(arms, build, data, n, intact)
        if np.array_equal(arms[0, 0], arms[0, 3]):
            raise ValueError("unexercised gap")
    if probe(build, bytes(len(data)), 1).any():
        raise ValueError("silent output")
    return dict(rejected=5, lengths=list(LENGTHS), silence=True)


def check(arms, build, data, n, intact):
    lost, _ = guarded(build, data, "pause", n, "energy")
    window = slice(200+n, 250+n)
    if (not np.array_equal(arms[0, 3], intact[window]) or
            not np.array_equal(arms[0, 0], lost[window])):
        raise ValueError("ENERGY samples differ")


def evaluate(build):
    def records(batch, *keys):
        obj = json.loads(REFERENCE.with_name(f"FE_F10_{batch}.results.json").read_text())
        for key in keys:
            obj = obj[key]
        rows = obj["rows"]
        index = {(r["case"], r["channel"], r["frames"]): r for r in rows}
        if len(rows) != 80 or len(index) != 80:
            raise ValueError("coverage mismatch")
        return index
    original = records("08", "stress")
    control = records("15", "gap")
    bounded = records("26", "B")
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            data = np.column_stack((mic[region, ch].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype(np.int16).tobytes()
            intact, _ = guarded(build, data, "intact", 1, "energy")
            for n in LENGTHS:
                key = case["case"], ch, n
                old = original.pop(key)
                if hashlib.sha256(data).hexdigest() != old["input_sha256"]:
                    raise ValueError("input drift")
                arms = probe(build, data, n)
                check(arms, build, data, n, intact)
                row = dict(case=key[0], channel=ch, frames=n)
                for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                    err = arms[:, :3, a:b]-arms[:, 3:, a:b]
                    power = np.mean(err**2, axis=(2, 3))
                    if (power[0, 0] != control[key][name]["pause"] or
                            bounded[key][name]["zero"] != old[name]["zero"]):
                        raise ValueError("power mismatch")
                    row[name] = dict(adaptive=power[0].tolist(), frozen=power[1].tolist(),
                                     bounded=bounded[key][name]["pause"])
                rows.append(row)
    if original:
        raise ValueError("missing views")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if "AP_AEC_BACKEND:STRING=NLMS" not in (args.build/"CMakeCache.txt").read_text().splitlines():
        raise ValueError("requires NLMS")
    print(json.dumps(test(args.build) if args.test else evaluate(args.build), allow_nan=False))
