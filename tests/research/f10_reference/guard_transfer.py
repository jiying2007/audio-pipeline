"""Frozen ONLINE-24 external checks. No selection on meeting data."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from meeting_transfer import clips
from motion_guard import Guard, Half
from motion_loss import render
from online import RATE, REFERENCE, activity, cases, estimate, observation, run, score, spectrum


def transfer(folder, cls):
    control = json.loads(REFERENCE.with_name("FE_F10_19.results.json").read_text())
    rows = control["external"]["rows"]
    signals = {i["meeting"]+"."+i["agent"]: x[:RATE] for i, x in clips(folder)}
    records = {c["case"]: (p, m.astype(float, order="F"))
               for c, p, m, _ in cases((1, 5, 9, 13))}
    expected = {(k, label, peak, lag) for k in (5, 13) for label in signals
                for peak in (750, 3000) for lag in range(3)}
    if len(signals) != 12 or len(rows) != 144:
        raise ValueError("unexpected coverage")
    result = []
    for row in rows:
        k, label, peak, lag = [row[key] for key in ("case", "source", "peak", "lag")]
        expected.remove((k, label, peak, lag))
        path, raw = records[k]
        flags = activity(path, 5)
        quiet = estimate(observation(records[k-4][1][4*RATE:5*RATE], spectrum, "mean"), "mean")
        near = np.rint(peak*signals[label]/max(abs(signals[label])))
        mix = raw[5*RATE:6*RATE]+np.column_stack((near, np.pad(near, (lag, 0))[:RATE]))
        if hashlib.sha256(mix.astype("<i2").tobytes()).hexdigest() != row["sha256"]:
            raise ValueError("input mismatch")
        baseline = score(mix[:, 0].copy(), near)
        original = score(run(mix, flags, quiet, "mean"), near)-baseline
        if not np.isfinite(original) or abs(original-row["mean"]["delta"]) > 1e-10:
            raise ValueError("control drift")
        delta = score(render(mix, flags, quiet, cls), near)-baseline
        result.append(dict(case=k, source=label, peak=peak, lag=lag, before=original,
                           delta=delta, met=bool(delta >= -.3)))
    if expected:
        raise ValueError("missing rows")
    return dict(rows=result, met=all(r["met"] for r in result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ami", type=Path)
    parser.add_argument("--half", action="store_true")
    args = parser.parse_args()
    print(json.dumps(transfer(args.ami, Half if args.half else Guard), allow_nan=False))
