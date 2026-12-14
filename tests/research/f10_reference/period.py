"""FE-F10-17-P. Verify period gating against the fixed and joint controls."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from freeze import compare, fixed, measure, probe, target_weights
from stress import REFERENCE


def period(program, data, mode="period"):
    p = subprocess.run([program, mode], input=data, capture_output=True, check=True, timeout=45)
    raw = np.frombuffer(p.stdout, np.float32).reshape(400, 417)
    extra = np.frombuffer(p.stderr, np.uint8).reshape(400)
    if not np.isfinite(raw).all() or np.any(extra > 1):
        raise ValueError("invalid replay")
    return raw, extra


def experiment(build, backend, mode="period"):
    old = json.loads(REFERENCE.read_text())["freeze"][backend]["rows"]
    tenth = json.loads(REFERENCE.with_name("FE_F10_10.results.json").read_text())
    previous = tenth["development"]["joint"][backend]["rows"]
    if len(old) != 10 or len(previous) != 10:
        raise ValueError("missing controls")
    rows = []
    weights = target_weights()
    for row, expected in zip(old, previous):
        profile, scene = row["profile"], row["scene"]
        data, original, target = fixed(build, profile, scene)
        if hashlib.sha256(data).hexdigest() != row["input_sha256"]:
            raise ValueError("input changed")
        program = build/"f10_replay"
        normal = probe(program, "normal", data, 417)
        joint = probe(program, "joint", data, 417)
        candidate, extra = period(program, data, mode)
        stream = np.frombuffer(data, np.float32).reshape(400, 323)
        changed = stream.copy()
        changed[250:, 3:] = 0
        future, flags = period(program, changed.tobytes(), mode)
        if not (np.array_equal(future[:250], candidate[:250])
                and np.array_equal(flags[:250], extra[:250])):
            raise ValueError("noncausal prefix")
        idx = np.flatnonzero(extra)
        first = int(idx[0]) if len(idx) else 400
        if not np.array_equal(candidate[:first], joint[:first]):
            raise ValueError("difference before first gate")
        baseline, control, current = [measure(t[:, :160], t[:, 160:], target, weights)
                                      for t in (normal, joint, candidate)]
        if not np.array_equal(normal[:, :160], original) or baseline != row["metrics"]["normal"]:
            raise ValueError("EMA drift")
        control.update(dt_frames=int(stream[200:, 2].sum()), met=compare(scene, baseline, control))
        if expected != dict(profile=profile, scene=scene, metrics=control):
            raise ValueError("JOINT drift")
        rows.append(dict(profile=profile, scene=scene, early_extra=int(extra[:200].sum()),
                         extra=int(extra[200:].sum()), first=first if first<400 else None,
                         baseline=baseline, joint=control, candidate=current,
                         met=compare(scene, baseline, current)))
    return dict(rows=rows, met=all(r["met"] for r in rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mdf", type=Path)
    p.add_argument("nlms", type=Path)
    p.add_argument("--mode", choices=("period", "filtered", "moving"), default="period")
    args = p.parse_args()
    results = {k:experiment(getattr(args, k), k, args.mode) for k in ("mdf", "nlms")}
    print(json.dumps(results, allow_nan=False))
