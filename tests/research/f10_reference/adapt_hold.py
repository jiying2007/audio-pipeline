"""FE-F10-30. Privileged timing control for coefficient motion only."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from freeze import compare, probe, signals


def execute(build, arm, profile, data):
    p = subprocess.run([build/arm, profile], input=data, capture_output=True, timeout=45, check=True)
    signal = np.frombuffer(p.stdout, np.float32).reshape(400, 483)
    trace = np.frombuffer(p.stderr, np.float32).reshape(400, 12)
    if not np.isfinite(signal).all() or not np.isfinite(trace).all():
        raise ValueError("nonfinite measurement")
    if not np.array_equal(signal[:, 1:3], trace[:, 9:11]):
        raise ValueError("backend arguments changed")
    return signal, trace


def measure(signal, target, column, offset):
    stats = {}
    for label, a, b in (("onset", 200, 210), ("late", 300, 399)):
        y = signal[a+offset:b+offset, column:column+160].astype(float).ravel()
        x = target[160*a:160*b]/32768
        power = np.sum(x*x)
        row = dict(power=np.mean(y*y))
        if power:
            row.update(projection=np.sum(y*x)/power, relative_error=np.sum((y-x)**2)/power)
        stats[label] = row
    return stats


def evaluate(build, profile, scene):
    mic, ref, target = signals(scene)
    pair = np.column_stack((mic.reshape(400, 160), ref.reshape(400, 160)))
    if not np.isfinite(pair).all() or abs(pair).max() > 32767:
        raise ValueError("invalid synthetic signal")
    raw = pair.astype(np.int16).tobytes()
    base, trace = execute(build, "f10_adapt", profile, raw)
    held, frozen = execute(build, "f10_hold", profile, raw)
    if not np.array_equal(probe(build/"f10_fixed", profile, raw, 483), base):
        raise ValueError("baseline mismatch")
    if (not np.array_equal(base[:200], held[:200]) or
            not np.array_equal(trace[:, :11], frozen[:, :11]) or
            not np.array_equal(trace[:200], frozen[:200]) or
            frozen[200:, 11].any() or not trace[:200, 11].any()):
        raise ValueError("uncontrolled state")
    result = dict(scene=scene, profile=profile, changed=int(trace[200:, 11].sum()),
                  dt=int(trace[200:, 10].sum()))
    for stage, column, offset in (("aec", 3, 0), ("output", 323, 1)):
        a, b = [measure(x, target, column, offset) for x in (base, held)]
        result[stage] = dict(base=a, held=b, met=compare(scene, a, b))
    return result


def run(paths):
    rows = []
    for backend, path in zip(("MDF", "NLMS"), paths):
        flags = (path/"CMakeCache.txt").read_text().splitlines()
        if "AP_AEC_BACKEND:STRING="+backend not in flags or "AP_NS_ESTIMATOR:STRING=EMA" not in flags:
            raise ValueError("build mismatch")
        for profile in ("call", "assistant"):
            for scene in ("echo", "jump", "tone", "double", "weak"):
                rows.append(dict(backend=backend, **evaluate(path, profile, scene)))
    return dict(rows=rows, met=all(r["output"]["met"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=2, type=Path)
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
