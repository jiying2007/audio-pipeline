"""ONLINE-22. Reproduce calibration on a separate stationary recording."""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from online import RATE, estimate, observation, run, spectrum
from spatial_compare import evaluate, process


def matched(builds, stationary):
    if stationary.shape != (RATE, 2):
        raise ValueError("expected exactly one second of stereo")
    raw = stationary.astype("=f4").tobytes()
    powers = [subprocess.check_output([b/"f10_calibrate"], input=raw, timeout=30) for b in builds]
    if powers[0] != powers[1]:
        raise ValueError("calibration differs across backends")
    history = np.zeros((101, 161))
    history[:, 20:150] = np.frombuffer(powers[0], "=f4").reshape(130, 101).T
    if not np.isfinite(history).all() or history.min() < 0:
        raise ValueError("invalid history")
    return estimate(history, "mean")


def diagnose(builds):
    programs = [b/"f10_spatial" for b in builds]
    tone = np.tile([0., 1., 0., -1.], 310*40)
    flags = np.ones(311, bool)
    rows = []
    for peak in (128, 1024, 8192, 32767):
        x = np.column_stack((peak*tone, -32767*tone))
        stationary = x[:RATE].copy()
        q = estimate(observation(stationary, spectrum, "mean"), "mean")
        rounded = q.astype("=f4").astype(float)
        c = matched(builds, stationary)
        ref = run(x, flags, q, "mean")
        rows.append(dict(peak=peak, q80=q[80], round_delta=rounded[80]-q[80],
                         c_delta=c[80]-q[80], residual=c[80]-rounded[80],
                         rounded_only=float(abs(run(x, flags, rounded, "mean")-ref).max()),
                         original=float(abs(process(programs, x, flags, q)-ref).max())))
    return rows


def trial(builds, ami):
    programs = [b/"f10_spatial" for b in builds]
    raw = bytes(RATE*2*4)
    for b in builds:
        for data, rc in ((raw[:-1], 2), (raw+b"x", 4),
                         (np.float32(np.nan).tobytes()+raw[4:], 3),
                         (np.float32(65537).tobytes()+raw[4:], 3)):
            p = subprocess.run([b/"f10_calibrate"], input=data, capture_output=True, timeout=30)
            if p.returncode != rc or p.stdout:
                raise ValueError("calibration rejection mismatch")
    if matched(builds, np.zeros((RATE, 2))).any():
        raise ValueError("nonzero silent calibration")
    tone = np.tile([0., 1., 0., -1.], 310*40)
    flags = np.ones(311, bool)
    rows = []
    for idle, level, peaks in ((32767, 32767, (128, 1024, 8192, 32767)),
                               (32767, 32766, (128, 1024)), (32766, 32767, (128, 1024))):
        for peak in peaks:
            stationary = np.column_stack((peak*tone[:RATE], -idle*tone[:RATE]))
            x = np.column_stack((peak*tone, -level*tone))
            q = estimate(observation(stationary, spectrum, "mean"), "mean")
            c = matched(builds, stationary)
            ref = run(x, flags, q, "mean")
            errors = [float(abs(process(programs, x, flags, v)-ref).max()) for v in (q, c)]
            rows.append(dict(peak=peak, idle=idle, level=level, before=errors[0], after=errors[1]))
    regular = evaluate(programs, ami, lambda x: matched(builds, x))
    return dict(margin=rows, regular=regular,
                numerical=regular["numerical"] and all(r["after"] <= .1 for r in rows)
                if ami is not None else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", nargs=2, type=Path)
    parser.add_argument("--trial", action="store_true")
    parser.add_argument("--ami", type=Path)
    args = parser.parse_args()
    for b, backend in zip(args.builds, ("MDF", "NLMS")):
        if "AP_AEC_BACKEND:STRING="+backend not in (b/"CMakeCache.txt").read_text().splitlines():
            raise ValueError("backend mismatch")
    data = trial(args.builds, args.ami) if args.trial else diagnose(args.builds)
    print(json.dumps(data, allow_nan=False))
