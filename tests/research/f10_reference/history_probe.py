"""FE-F10-77: offline boundary ablation of the paired Follow power histories."""
import argparse
import json

import numpy as np

import continuous_motion as protocol
from motion_corr import MID


def run():
    source = protocol.evidence("76.results", "89a17f36ab31ee0e734c5df9916a2346eafa4678b6c5cff56822a21c40538d02")["development"]
    original = protocol.play
    traces = []

    def intervene(model, pair, quiet, flags):
        if len(flags) == 101:
            return original(model, pair, quiet, flags)
        a, b = model(quiet), model(quiet)
        frames = np.pad(pair, ((0, 160), (0, 0))).reshape(-1, 160, 2)
        if len(frames) != len(flags) or len(flags) != 201:
            raise ValueError("boundary")
        audio, extra, w, prev = [], [], [], []
        for i, (frame, flag) in enumerate(zip(frames, flags)):
            if i == 100:
                b.levels.clear()
                b.upper.clear()
            baseline = a.process(frame, flag)
            y = b.process(frame, flag)
            if i < 100 and baseline.tobytes() != y.tobytes():
                raise ValueError("pre-intervention drift")
            votes = [not s.band[MID].any() and not s.extra for s in (a, b)]
            if votes[0] != votes[1] or a.signs != b.signs or a.corr != b.corr:
                raise ValueError("W decision drift")
            w.append(votes[0])
            audio.append(y)
            prev.append(bool(a.extra))
            extra.append(bool(b.extra))
        if (not np.isfinite(audio).all() or a.levels != b.levels or a.upper != b.upper):
            raise ValueError("invalid trace or history convergence")
        traces.append(dict(w=int(sum(w[101:])), before=int(sum(prev[101:])),
                           after=int(sum(extra[101:])), old_extra=np.flatnonzero(prev).tolist()))
        return np.concatenate(audio[1:]), np.array(extra)

    if protocol.run() != source:
        raise ValueError("baseline drift")
    try:
        protocol.play = intervene
        result = protocol.run()
    finally:
        protocol.play = original
    if len(traces) != 130:
        raise ValueError("trace coverage")
    base = {k: traces[i] for k, i in ((5, 0), (13, 65))}
    injections = [t for i, t in enumerate(traces) if i not in (0, 65)]
    for row, prior, t in zip(result["rows"], source["rows"], injections):
        if row["sha256"] != prior["sha256"] or t.pop("old_extra") != prior["extra"]:
            raise ValueError("trace identity")
        row["history"] = t
    result["pure"] = base
    return result


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(run(), allow_nan=False))
