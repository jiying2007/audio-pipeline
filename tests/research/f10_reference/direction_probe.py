"""FE-F10-78: isolate the W voting history after power-history ablation."""
import argparse
from collections import deque
import json

import numpy as np

import continuous_motion as protocol
from motion_corr import MID


def run():
    prior = protocol.evidence("77.results", "ad9f016e436bb225c0194be1d9f11ea00041299855297c615219a1c544a96ce0")["diagnostics"]
    original = protocol.play
    trials = deque()
    votes = []

    def paired(model, pair, quiet, flags):
        if len(flags) == 101:
            return original(model, pair, quiet, flags)
        a, b = model(quiet), model(quiet)
        frames = np.pad(pair, ((0, 160), (0, 0))).reshape(-1, 160, 2)
        if len(frames) != len(flags) or len(flags) != 201:
            raise ValueError("coverage")
        audio, extra, w = [[], []], [[], []], [[], []]
        for i, (frame, active) in enumerate(zip(frames, flags)):
            if i == 100:
                for state in (a, b):
                    state.levels.clear()
                    state.upper.clear()
                b.corr.clear()
                b.signs.clear()
            for j, state in enumerate((a, b)):
                audio[j].append(state.process(frame, active))
                extra[j].append(bool(state.extra))
                w[j].append(not state.band[MID].any() and not state.extra)
            if i < 100 and audio[0][-1].tobytes() != audio[1][-1].tobytes():
                raise ValueError("prefix")
            if a.levels != b.levels or a.upper != b.upper or a.scale != b.scale:
                raise ValueError("power drift")
        if a.corr != b.corr or a.signs != b.signs or not np.isfinite(audio).all():
            raise ValueError("convergence")
        votes.append([sum(v[101:]) for v in w])
        trials.append((protocol.digest(pair), np.concatenate(audio[1][1:]), np.array(extra[1])))
        return np.concatenate(audio[0][1:]), np.array(extra[0])

    def replay(model, pair, quiet, flags):
        if len(flags) == 101:
            return original(model, pair, quiet, flags)
        digest, y, extra = trials.popleft()
        if digest != protocol.digest(pair):
            raise ValueError("order drift")
        return y, extra

    try:
        protocol.play = paired
        control = protocol.run()
        protocol.play = replay
        result = protocol.run()
    finally:
        protocol.play = original
    if trials or len(votes) != 130 or control["drops"] != prior["drops"]:
        raise ValueError("coverage or pure motion drift")
    result["pure_votes"] = [votes[0], votes[65]]
    pairs = [v for i, v in enumerate(votes) if i not in (0, 65)]
    for old, base, row, (a, b) in zip(prior["rows"], control["rows"], result["rows"], pairs):
        if base != {k: v for k, v in old.items() if k != "history"} or a != old["history"]["w"]:
            raise ValueError("power-only control drift")
        row.update(w_before=a, w_after=b)
    return result


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(run(), allow_nan=False))
