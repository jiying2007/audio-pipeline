"""ONLINE-25-D. Causal delay-direction agreement, development reference."""
import argparse
from collections import deque
import json
from pathlib import Path

import numpy as np

from guard_transfer import transfer
from motion_corr import MID, PHASE
from motion_guard import Half, check
from motion_loss import evaluate, render
from online import RATE, WINDOW, Spatial, activity, cases, estimate, observation, powers, spectrum


def evidence(pair):
    left, right = np.fft.rfft(pair.T*WINDOW)[:, MID]
    energy = .5*(np.vdot(left, left).real+np.vdot(right, right).real)
    curve = (PHASE @ (left*right.conj())).real/max(energy, 1e-15)
    peak = float(curve.max())
    direction = 0
    if peak > 0 and np.count_nonzero(curve == peak) == 1:
        direction = int(np.sign(curve.argmax()-2))
    return peak, direction


class Direction(Half):
    weighted = False

    def __init__(self, quiet, mode="mean"):
        super().__init__(quiet, mode)
        self.signs = deque(maxlen=self.corr.maxlen)

    def process(self, hop, active):
        if hop.shape != (160, 2) or not np.isfinite(hop).all():
            raise ValueError("invalid input")
        if active:
            peak, sign = evidence(np.vstack((self.previous, hop)))
            self.corr.append(peak)
            self.signs.append(sign)
        else:
            self.corr.clear()
            self.signs.clear()
        total = sum(self.corr)
        agreement = abs(sum(self.signs))
        if self.weighted and active:
            agreement *= np.sqrt(max(0., total/len(self.corr)))
        level = max(total, agreement)
        self.band[MID] = not (active and level >= self.threshold*len(self.corr))
        return Spatial.process(self, hop, active)


class Weighted(Direction):
    weighted = True


def directional_noise(cls, scale=1.):
    records = {c["case"]: (p, m.astype(float, order="F"))
               for c, p, m, _ in cases((1, 5, 9, 13))}
    rows = []
    for k in (5, 13):
        path, mic = records[k]
        quiet = estimate(observation(records[k-4][1][4*RATE:5*RATE], spectrum, "mean"), "mean")
        for start in (5, 4):
            flags = activity(path, start)
            x = mic[start*RATE:(start+1)*RATE, 0]
            for lag in (-1, 1):
                second = np.r_[0., x[:-1]] if lag == 1 else np.r_[x[1:], 0.]
                pair = np.column_stack((x, scale*second))
                drop = []
                for model in (Spatial, Half, cls):
                    y = render(pair, flags, quiet, model)
                    drop.append(float(10*np.log10(powers(x)[0]/powers(y)[0])))
                rows.append(dict(case=k, start=start, lag=lag, mid_drop=drop))
    return rows


def validate(cls):
    check(cls)
    rng = np.random.RandomState(25)
    x = rng.randn(320)
    for lag in range(-2, 3):
        pair = np.column_stack((x, np.roll(x, lag)))
        if evidence(pair)[1] != np.sign(lag) or evidence(pair[:, ::-1])[1] != -np.sign(lag):
            raise ValueError("direction error")
    if evidence(np.column_stack((x, x*0))) != (0., 0):
        raise ValueError("missing channel voted")
    state = cls(np.zeros(161))
    for _ in range(110):
        state.process(np.column_stack((x[:160], np.roll(x[:160], 1))), True)
    if len(state.signs) != 101:
        raise ValueError("unbounded delay history")
    state.process(np.zeros((160, 2)), False)
    if state.signs:
        raise ValueError("stale direction")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--ami", type=Path)
    group.add_argument("--imbalance", action="store_true")
    parser.add_argument("--weighted", action="store_true")
    args = parser.parse_args()
    cls = Weighted if args.weighted else Direction
    validate(cls)
    if args.imbalance:
        result = directional_noise(cls, .25)
    elif args.ami:
        result = transfer(args.ami, cls)
    else:
        result = dict(rows=evaluate(cls, False), stress=directional_noise(cls))
    print(json.dumps(result, allow_nan=False))
