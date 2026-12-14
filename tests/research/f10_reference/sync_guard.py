"""FE-F10-69: complementary zero-lag mid-band speech protection."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path

import numpy as np

import array_motion
from channel_stress import fixtures, variants
from guard_direction import Weighted, evidence, validate
from motion_corr import MID, PHASE
from motion_loss import render
from online import Spatial, WINDOW, powers, score


def synchronous(pair):
    a, b = np.fft.rfft(pair.T*WINDOW)[:, MID]
    norm = np.sqrt(np.vdot(a, a).real*np.vdot(b, b).real)
    if not norm:
        return 0.
    peaks = abs((PHASE @ (a*b.conj())).real)
    if peaks[2] <= max(peaks[0], peaks[1], peaks[3], peaks[4]):
        return 0.
    return float(peaks[2]/norm)


class SyncGuard(Weighted):
    def __init__(self, quiet, mode="mean"):
        super().__init__(quiet, mode)
        self.sync = deque(maxlen=self.corr.maxlen)

    def process(self, hop, active):
        if hop.shape != (160, 2) or not np.isfinite(hop).all():
            raise ValueError("invalid input")
        if active:
            pair = np.vstack((self.previous, hop))
            peak, sign = evidence(pair)
            self.corr.append(peak)
            self.signs.append(sign)
            self.sync.append(synchronous(pair))
            total = sum(self.corr)
            agreement = abs(sum(self.signs))*np.sqrt(max(0., total/len(self.corr)))
            self.band[MID] = max(total, agreement, sum(self.sync)) < self.threshold*len(self.corr)
        else:
            self.corr.clear()
            self.signs.clear()
            self.sync.clear()
            self.band[MID] = True
        return Spatial.process(self, hop, active)


def check():
    validate(SyncGuard)
    x = np.random.RandomState(69).randn(320)
    for scale in (0., .25, -1.):
        pair = np.column_stack((x, x*scale))
        for view in (pair, pair[:, ::-1]):
            if abs(synchronous(view)-float(bool(scale))) > 1e-12:
                raise ValueError("imbalance")
    state = SyncGuard(np.zeros(161))
    z = np.zeros((160, 2))
    for _ in range(105):
        state.process(z, True)
    if len(state.sync) != 101 or any(state.sync):
        raise ValueError("silent evidence")
    state.process(z, False)
    if state.sync or not state.band[MID].all():
        raise ValueError("reset")


def run():
    source = array_motion.evidence("68.results", "14610e8e6334195eea0805bc2d03dec3ce8fe20986cc8776ef06ed777cca9676")
    controls = {r["sha256"]: r for r in source["rows"]}
    rows, drops, negative = [], [], []
    for k, start, motion, flags, quiet, original, filtered in fixtures():
        x = motion[:, 0]
        y = render(motion, flags, quiet, SyncGuard)
        drops.append(dict(case=k, start=start, drop=(10*np.log10(powers(x)/powers(y))).tolist()))
        for scale, lag in ((1, -1), (1, 1), (.25, -1), (.25, 1), (.25, 0)):
            other = np.roll(x, lag)
            if lag:
                other[0 if lag > 0 else -1] = 0.
            pair = np.column_stack((x, scale*other))
            values = [10*np.log10(powers(x)[0]/powers(render(pair, flags, quiet, cls))[0])
                      for cls in (Weighted, SyncGuard)]
            negative.append(dict(case=k, start=start, scale=scale, lag=lag, w=values[0], new=values[1]))
        for kind, voice in (("original", original), ("mid", filtered)):
            for scale in (1, .5):
                v = voice*scale
                for mode, other in variants(v):
                    mixed = motion+np.column_stack((v, other))
                    digest = hashlib.sha256(mixed.astype("<f8").tobytes()).hexdigest()
                    prior = controls.pop(digest)
                    out = render(mixed, flags, quiet, SyncGuard)
                    delta = score(out, v)-score(mixed[:, 0], v)
                    rows.append(dict(case=k, start=start, kind=kind, scale=scale, mode=mode,
                                     sha256=digest, previous=prior["met"], delta=delta, met=bool(delta >= -.3)))
    if controls or len(rows) != 128 or len(negative) != 20:
        raise ValueError("coverage")
    return dict(rows=rows, drops=drops, negative=negative)


def evaluate(ami, arrays):
    old = array_motion.evidence("46.results", "25a2fe4708255dc68145891b124e4e33e967e7560f633691f22590db6a75eeb9")["evaluation"]["rows"]
    saved = array_motion.Weighted
    try:
        array_motion.Weighted = SyncGuard
        rows = array_motion.evaluate(ami, arrays)["rows"]
    finally:
        array_motion.Weighted = saved
    if len(rows) != len(old) or len(rows) != 64:
        raise ValueError("evaluation coverage")
    for r, p in zip(rows, old):
        if r["sha256"] != p["sha256"] or any(r["results"][k] != p["results"][k]
                                              for k in ("mean", "direction", "half")):
            raise ValueError("control drift")
        r["results"]["sync"] = r["results"].pop("weighted")
        r["results"]["weighted"] = p["results"]["weighted"]
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", type=Path, nargs=2)
    args = parser.parse_args()
    check()
    print(json.dumps(evaluate(*args.validation) if args.validation else run(), allow_nan=False))
