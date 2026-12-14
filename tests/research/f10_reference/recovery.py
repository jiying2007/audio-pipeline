"""GAP-06. Confirm instrumented outputs before interpreting adaptation history."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from transfer import RATE, cases


WINDOWS = {"before": (190, 200), "gap": (200, 210),
           "early": (210, 215), "late": (215, 260)}
NAMES = ("weight_norm", "step_norm", "history", "calls", "predicted_power")


def trace(build, arm, data, cadence=False, length=10):
    args = [arm, str(length)]
    name = "f10_cadence" if cadence else "f10_trace_state"
    p = subprocess.run([str(build / name), *args], input=data,
                       capture_output=True, check=True, timeout=45)
    if not cadence and p.stdout != subprocess.check_output(
            [str(build / "f10_gap"), *args], input=data, timeout=45):
        raise ValueError("state probe changed PCM")
    y = np.frombuffer(p.stdout, np.float32).reshape(400, 160).astype(float)
    stats = np.frombuffer(p.stderr, np.float64).reshape(400, len(NAMES))
    if not (np.isfinite(y).all() and np.isfinite(stats).all()):
        raise ValueError("nonfinite AEC trace")
    if arm == "pause" and np.any(stats[200:200+length, [1, 3]] != 0):
        raise ValueError("adaptation while paused")
    return y, stats


def experiment(build, cadence=False):
    for case, _, mic, ref in cases((3, 4, 7, 8, 11, 12, 15, 16)):
        start = int((case["window_sec"][0]-0.5)*RATE)
        region = slice(start, start + 64000)
        data = np.column_stack((mic[region, 0].reshape(-1, 160),
                                ref[region].reshape(-1, 160))).astype(np.int16).tobytes()
        arms = {}
        for arm in ("intact", "zero", "pause"):
            y, stats = trace(build, arm, data)
            if cadence:
                other, observed = trace(build, arm, data, True)
                limit = 210 if arm == "pause" else 400
                if (y[:limit].tobytes() != other[:limit].tobytes() or
                        not np.array_equal(stats[:limit], observed[:limit])):
                    raise ValueError("unexpected scheduler control difference")
                if arm == "zero":
                    calls = stats[210:, 3]
                if arm == "pause":
                    if not np.array_equal(calls, observed[210:, 3]):
                        raise ValueError("recovery cadence mismatch")
                    y, stats = other, observed
            if arm == "intact":
                target, baseline = y, stats
            elif not (np.array_equal(y[:200], target[:200]) and
                      np.array_equal(stats[:200], baseline[:200])):
                raise ValueError("mismatched pre-gap states")
            row = {}
            for name, (a, b) in WINDOWS.items():
                part = stats[a:b]
                row[name] = dict(zip(NAMES, np.mean(part, axis=0)))
                row[name].update(calls=int(np.sum(part[:, 3])),
                                 mse=np.mean((y[a:b] - target[a:b])**2))
            arms[arm] = row
        def recovery_mse(arm):
            return 0.1*arms[arm]["early"]["mse"] + 0.9*arms[arm]["late"]["mse"]
        zero, pause = recovery_mse("zero"), recovery_mse("pause")
        delta = 10*np.log10(pause / zero) if min(pause, zero) > 0 else None
        yield dict(case=case["case"], arms=arms, delta_db=delta)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("--cadence", action="store_true")
    args = parser.parse_args()
    rows = list(experiment(args.build.resolve(), args.cadence))
    values = [r["delta_db"] for r in rows]
    met = None not in values and len(values) == 8 and max(values) <= 0.3 and min(values) <= -1
    print(json.dumps(dict(rows=rows, cadence=args.cadence, met=bool(met)), allow_nan=False, sort_keys=True))
