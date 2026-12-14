"""FE-F10-72: temporal variation of active mid-band power."""
import argparse
from collections import deque
import json
from pathlib import Path

import numpy as np

import sync_guard as bench
from guard_direction import Weighted, evidence, validate
from motion_corr import MID
from online import Spatial, WINDOW


def burst(history):
    # Population variance exceeds the squared mean. Zero history never votes.
    return len(history)*sum(x*x for x in history) > 2*sum(history)**2


class Modulation(Weighted):
    def __init__(self, quiet, mode="mean"):
        super().__init__(quiet, mode)
        self.levels = deque(maxlen=self.corr.maxlen)

    def process(self, hop, active):
        if hop.shape != (160, 2) or not np.isfinite(hop).all():
            raise ValueError("invalid input")
        if active:
            pair = np.vstack((self.previous, hop))
            peak, sign = evidence(pair)
            self.corr.append(peak)
            self.signs.append(sign)
            total = sum(self.corr)
            agreement = abs(sum(self.signs))*np.sqrt(max(0., total/len(self.corr)))
            protect = max(total, agreement) >= self.threshold*len(self.corr)
            bins = np.fft.rfft(pair[:, 0]*WINDOW)[MID]
            self.levels.append(float(np.vdot(bins, bins).real))
            self.band[MID] = not (protect or burst(self.levels))
        else:
            self.corr.clear()
            self.signs.clear()
            self.levels.clear()
            self.band[MID] = True
        return Spatial.process(self, hop, active)


def check():
    validate(Modulation)
    if any(burst(v) for v in ([], [0], [3]*101, [0, 2])) or not burst([0, 0, 2]):
        raise ValueError("variation")
    state = Modulation(np.zeros(161))
    z = np.zeros((160, 2))
    for _ in range(105):
        state.process(z, True)
    if len(state.levels) != 101 or any(state.levels) or not state.band[MID].all():
        raise ValueError("silence")
    hop = z.copy()
    hop[:, 0] = np.cos(np.pi*np.arange(160)/4)
    state.process(hop, True)
    if state.band[MID].any():
        raise ValueError("burst without second channel")
    state.process(z, False)
    if state.levels or not state.band[MID].all():
        raise ValueError("reset")


def run(roots):
    check()
    saved = bench.SyncGuard
    try:
        bench.SyncGuard = Modulation
        if roots:
            result = bench.evaluate(*roots)
            for row in result["rows"]:
                row["results"]["modulation"] = row["results"].pop("sync")
            return result
        result = bench.run()
    finally:
        bench.SyncGuard = saved
    prior = bench.array_motion.evidence("71.results", "3adb0b672af3074b765fe1fd2ded12531d531f4942c7c1e7169f159a59a22213")["development"]
    if [r["sha256"] for r in result["rows"]] != [r["sha256"] for r in prior["rows"]]:
        raise ValueError("development inputs")
    for a, b in zip(result["negative"], prior["negative"]):
        if any(a[k] != b[k] for k in ("case", "start", "scale", "lag", "w")):
            raise ValueError("noise controls")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", type=Path, nargs=2)
    print(json.dumps(run(parser.parse_args().validation), allow_nan=False))
