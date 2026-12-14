"""ONLINE-19-V. Check frozen dual-mic processing with AMI injections."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from meeting_transfer import clips
from online import RATE, activity, cases, estimate, observation, run, score, spectrum


def experiment(folder):
    sources = list(clips(folder))
    if len(sources) != 12 or any(x is None for _, x in sources):
        raise ValueError("incomplete injection set")
    records = {c["case"]:(path, mic.astype(float, order="F"))
               for c, path, mic, _ in cases((1, 5, 9, 13))}
    rows = []
    for k in (5, 13):
        path, mic = records[k]
        still = records[k-4][1][4*RATE:5*RATE]
        motion = mic[5*RATE:6*RATE]
        active = activity(path, 5)
        quiet = {m:estimate(observation(still, spectrum, m), m) for m in ("subtract", "mean")}
        for info, signal in sources:
            x = signal[:RATE]
            if not np.max(abs(x)):
                raise ValueError("silent prefix")
            for peak in (750, 3000):
                near = np.rint(peak*x/np.max(abs(x)))
                for lag in (0, 1, 2):
                    mix = motion + np.column_stack((near, np.pad(near, (lag, 0))[:RATE]))
                    if not np.isfinite(mix).all() or mix.min() < -32768 or mix.max() > 32767:
                        raise ValueError("invalid mixture")
                    baseline = score(mix[:, 0].copy(), near)
                    projected = near @ mix[:, 0]
                    if not projected:
                        raise ValueError("zero projection")
                    row = dict(case=k, source=info["meeting"]+"."+info["agent"], peak=peak,
                               lag=lag, baseline=baseline,
                               sha256=hashlib.sha256(mix.astype("<i2").tobytes()).hexdigest())
                    for mode, calibration in quiet.items():
                        out = run(mix, active, calibration, mode)
                        delta = score(out, near)-baseline
                        row[mode] = dict(delta=delta, projection_ratio=(near @ out)/projected,
                                         met=bool(delta >= -.3))
                    rows.append(row)
    if len(rows) != 144:
        raise ValueError("incomplete coverage")
    return dict(rows=rows, met=all(r["mean"]["met"] for r in rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ami", type=Path)
    print(json.dumps(experiment(p.parse_args().ami), allow_nan=False))
