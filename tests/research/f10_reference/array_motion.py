"""FE-F10-46. Offline mixtures of AMI pairs and local movement recordings."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from array_transfer import ROOT, verify, windows
from guard_direction import Direction, Weighted
from motion_guard import Half
from motion_loss import Spatial, render
from online import RATE, activity, cases, estimate, observation, run, score, spectrum


def evidence(name, digest):
    raw = (ROOT/("FE_F10_"+name+".json")).read_bytes()
    verify(raw, digest)
    return json.loads(raw)


def evaluate(ami, arrays):
    lock = evidence("45_INPUTS", "a7c18f71234f9f871f99cd49f2db816d572f693234ea6243ef3228a2babe9fbf")
    prior = evidence("45.results", "662557faa36901da11caccfbbcc417582d1544180f24ad04d2a7d20602e498ca")
    frozen = evidence("25.results", "e4785676f49cc73278d79fd59182a60f72b3dbe7d96c950783428a5f6268813b")
    for name, digest in frozen["sha256"].items():
        if name.endswith((".py", ".c")):
            verify((ROOT.parents[2]/name).read_bytes(), digest)
    selected = list(windows(ami, arrays, lock["audio"]))
    if [info for info, _ in selected] != prior["evaluation"]["clips"]:
        raise ValueError("window drift")
    arms = dict(mean=Spatial, half=Half, direction=Direction, weighted=Weighted)
    for cls in arms.values():
        try:
            cls(np.zeros(161), "mean").process(np.full((160, 2), np.nan), True)
        except ValueError:
            continue
        raise ValueError("invalid input not rejected")
    records = {c["case"]: (p, m.astype(float, order="F")) for c, p, m, _ in cases((1, 5, 9, 13))}
    rows = []
    for k in (5, 13):
        folder, raw = records[k]
        flags = activity(folder, 5)
        quiet = estimate(observation(records[k-4][1][4*RATE:5*RATE], spectrum, "mean"), "mean")
        for info, signal in selected:
            if signal is None:
                continue
            pair = signal[:RATE]
            for peak in (750, 3000):
                near = np.rint(peak*pair/np.max(abs(pair)))
                for mode in ("paired", "copy"):
                    speech = near if mode == "paired" else near[:, [0, 0]]
                    mixed = raw[5*RATE:6*RATE]+speech
                    if not np.isfinite(mixed).all() or np.max(abs(mixed)) > 32767:
                        raise ValueError("invalid mixture")
                    baseline = score(mixed[:, 0].copy(), near[:, 0])
                    results = {}
                    for arm, cls in arms.items():
                        output = render(mixed, flags, quiet, cls)
                        if arm == "mean" and not np.array_equal(output, run(mixed, flags, quiet, "mean")):
                            raise ValueError("mean control drift")
                        delta = score(output, near[:, 0])-baseline
                        if not np.isfinite(delta):
                            raise ValueError("invalid score")
                        results[arm] = dict(delta=delta, met=bool(delta >= -.3))
                    rows.append(dict(case=k, mode=mode, peak=peak, clip=info["sha256"],
                                     sha256=hashlib.sha256(mixed.astype("<i2").tobytes()).hexdigest(),
                                     baseline=baseline, results=results))
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ami", type=Path)
    parser.add_argument("arrays", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.ami, args.arrays), allow_nan=False))
