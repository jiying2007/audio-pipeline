"""FE-F10-75: scale earlier mid-band calibration by high-band growth."""
import argparse
from collections import deque
from functools import partial
import json
from pathlib import Path

import numpy as np

from prior_motion import (Prior, MID, RATE, Spatial, WINDOW, activity, calibrate, cases,
                          correlation, development, digest, evaluate, evidence, fixtures, validate)


def factor(high, count, reference):
    return max(1., high/(count*reference)) if reference and count else 1.


class Follow(Prior):
    def __init__(self, quiet, mode="mean", background=0., high=0.):
        super().__init__(quiet, mode, background)
        if not np.isfinite(high) or high < 0:
            raise ValueError("invalid high calibration")
        self.high = high
        self.upper = deque(maxlen=self.levels.maxlen)
        self.scale = 1.
        self.extra = False

    def process(self, hop, active):
        if hop.shape != (160, 2) or not np.isfinite(hop).all():
            raise ValueError("invalid input")
        if active:
            pair = np.vstack((self.previous, hop))
            peak, sign = correlation(pair)
            self.corr.append(peak)
            self.signs.append(sign)
            total = sum(self.corr)
            agreement = abs(sum(self.signs))*np.sqrt(max(0., total/len(self.corr)))
            protect = max(total, agreement) >= self.threshold*len(self.corr)
            bins = np.fft.rfft(pair[:, 0]*WINDOW)
            self.levels.append(float(np.vdot(bins[MID], bins[MID]).real))
            self.upper.append(float(np.vdot(bins[68:150], bins[68:150]).real))
            self.scale = factor(sum(self.upper), len(self.upper), self.high)
            self.extra = (not protect and self.high > 0 and self.background > 0 and
                          sum(self.levels) > 2*self.background*len(self.levels)*self.scale)
            self.band[MID] = not (protect or self.extra)
        else:
            self.corr.clear()
            self.signs.clear()
            self.levels.clear()
            self.upper.clear()
            self.extra = False
            self.scale = 1.
            self.band[MID] = True
        return Spatial.process(self, hop, active)


def check():
    validate(partial(Follow, background=1., high=1.))
    if [factor(x, 2, 3.) for x in (0., 6., 12.)] != [1., 1., 2.]:
        raise ValueError("scale")
    z = np.zeros((160, 2))
    state = Follow(np.zeros(161), background=1., high=1.)
    for _ in range(105):
        state.process(z, True)
    if len(state.upper) != 101 or state.extra or state.scale != 1:
        raise ValueError("silence")
    state.process(z, False)
    if state.upper or state.levels:
        raise ValueError("reset")
    tone = z.copy()
    tone[:, 0] = np.cos(np.pi*np.arange(160)/4)
    for bg, hi in ((1., 0.), (0., 1.)):
        state = Follow(np.zeros(161), background=bg, high=hi)
        state.process(tone, True)
        if state.extra or not state.band[MID].all():
            raise ValueError("missing calibration")
    try:
        Follow(np.zeros(161), high=np.nan)
    except ValueError:
        return
    raise ValueError("invalid calibration accepted")


def run(roots):
    check()
    old = evidence("74.results", "cd52fc5cccf66790b551731503a707375500c8922e1047515f67a274d6ea6be2")["development"]
    models, calibration = {}, []
    for c, folder, raw, _ in cases((5, 13)):
        k = c["case"]
        x = raw[3*RATE:4*RATE, 0].astype(float)
        flags = activity(folder, 3)
        level = calibrate(x, flags)
        frames = np.lib.stride_tricks.sliding_window_view(x, 320)[::160][flags[1:-1]]
        high = float((abs(np.fft.rfft(frames*WINDOW)[:, 68:150])**2).sum(1).mean())
        row = dict(case=k, frames=len(frames), sha256=digest(x.astype("<i2")), background=level)
        if row not in old["calibration"] or high <= 0:
            raise ValueError("calibration drift")
        calibration.append(dict(row, high=high))
        models[k] = partial(Follow, background=level, high=high)
    if roots:
        return dict(evaluate(models, *roots), calibration=calibration)
    result = development(models)
    if [r["sha256"] for r in result["rows"]] != [r["sha256"] for r in old["rows"]]:
        raise ValueError("input drift")
    audit = []
    for k, start, motion, flags, quiet, *_ in fixtures():
        state = models[k](quiet)
        trace = []
        for hop, flag in zip(np.pad(motion, ((0, 160), (0, 0))).reshape(-1, 160, 2), flags):
            state.process(hop, flag)
            trace.append([state.scale, bool(state.extra)])
        audit.append(dict(case=k, start=start, trace=trace))
    return dict(result, calibration=calibration, audit=audit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", nargs=2, type=Path)
    print(json.dumps(run(parser.parse_args().validation), allow_nan=False))
