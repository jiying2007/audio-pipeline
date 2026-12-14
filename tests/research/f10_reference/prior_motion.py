"""FE-F10-74: causal mid-band power relative to an earlier motion segment."""
import argparse
from collections import deque
from functools import partial
import hashlib
import json
from pathlib import Path

import numpy as np

from array_motion import evidence, windows
from channel_stress import fixtures, variants
from guard_direction import Weighted, evidence as correlation, validate
from motion_corr import MID
from motion_loss import render
from online import RATE, Spatial, WINDOW, activity, cases, powers, score


def calibrate(x, flags):
    if x.shape != (RATE,) or len(flags) != 101 or not np.isfinite(x).all():
        raise ValueError("invalid calibration")
    frames = np.lib.stride_tricks.sliding_window_view(x, 320)[::160]
    selected = frames[flags[1:-1]]
    if not len(selected):
        return 0.
    return float((abs(np.fft.rfft(selected*WINDOW)[:, MID])**2).sum(1).mean())


class Prior(Weighted):
    def __init__(self, quiet, mode="mean", background=0.):
        super().__init__(quiet, mode)
        if not np.isfinite(background) or background < 0:
            raise ValueError("invalid background")
        self.background = background
        self.levels = deque(maxlen=self.corr.maxlen)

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
            bins = np.fft.rfft(pair[:, 0]*WINDOW)[MID]
            self.levels.append(float(np.vdot(bins, bins).real))
            excess = self.background > 0 and sum(self.levels) > 2*self.background*len(self.levels)
            self.band[MID] = not (protect or excess)
        else:
            self.corr.clear()
            self.signs.clear()
            self.levels.clear()
            self.band[MID] = True
        return Spatial.process(self, hop, active)


def check():
    validate(partial(Prior, background=1.))
    flags = np.ones(101, bool)
    x = np.random.RandomState(74).randn(RATE, 2)
    q = np.zeros(161)
    if calibrate(x[:, 0], ~flags) or calibrate(np.zeros(RATE), flags):
        raise ValueError("empty reference")
    if not np.array_equal(render(x, flags, q, Prior), render(x, flags, q, Weighted)):
        raise ValueError("uncalibrated drift")
    state = Prior(q, background=1.)
    for _ in range(105):
        state.process(np.zeros((160, 2)), True)
    if len(state.levels) != 101 or not state.band[MID].all():
        raise ValueError("silent history")
    state.process(np.zeros((160, 2)), False)
    if state.levels:
        raise ValueError("reset")
    try:
        Prior(q, background=np.nan)
    except ValueError:
        return
    raise ValueError("nonfinite background")


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def development(models):
    source = evidence("68.results", "14610e8e6334195eea0805bc2d03dec3ce8fe20986cc8776ef06ed777cca9676")
    controls = {r["sha256"]: r for r in source["rows"]}
    previous = evidence("69.results", "3041adf83e4c596a265dbd3198b6e58e759954a1a01dba1e1f3d63e216ea8924")["development"]["negative"]
    rows, drops, negative = [], [], []
    for k, start, motion, flags, quiet, original, filtered in fixtures():
        model = models[k]
        x = motion[:, 0]
        y = render(motion, flags, quiet, model)
        drops.append(dict(case=k, start=start, drop=(10*np.log10(powers(x)/powers(y))).tolist()))
        for r in previous:
            if (r["case"], r["start"]) != (k, start):
                continue
            lag = r["lag"]
            other = np.roll(x, lag)
            if lag:
                other[0 if lag > 0 else -1] = 0.
            pair = np.column_stack((x, r["scale"]*other))
            w, new = [10*np.log10(powers(x)[0]/powers(render(pair, flags, quiet, cls))[0])
                      for cls in (Weighted, model)]
            if abs(w-r["w"]) > 1e-10:
                raise ValueError("negative drift")
            negative.append(dict(r, new=new))
        for voice in (original, filtered):
            for scale in (1, .5):
                v = scale*voice
                for _, other in variants(v):
                    pair = motion+np.column_stack((v, other))
                    old = controls.pop(digest(pair.astype("<f8")))
                    out = render(pair, flags, quiet, model)
                    delta = score(out, v)-score(pair[:, 0], v)
                    rows.append(dict({key: old[key] for key in ("case", "start", "mode", "scale", "kind", "sha256")},
                                     previous=old["met"], delta=delta, met=bool(delta >= -.3)))
    if controls or len(rows) != 128 or len(negative) != 20:
        raise ValueError("development coverage")
    return dict(rows=rows, drops=drops, negative=negative)


def evaluate(models, ami, arrays):
    lock = evidence("45_INPUTS", "a7c18f71234f9f871f99cd49f2db816d572f693234ea6243ef3228a2babe9fbf")
    prior = evidence("46.results", "25a2fe4708255dc68145891b124e4e33e967e7560f633691f22590db6a75eeb9")["evaluation"]["rows"]
    clips = {info["sha256"]: v[:RATE] for info, v in windows(ami, arrays, lock["audio"]) if v is not None}
    records = {k: (motion, flags, quiet) for k, start, motion, flags, quiet, *_ in fixtures() if start == 5}
    rows = []
    for r in prior:
        k = r["case"]
        motion, flags, quiet = records[k]
        pair = clips[r["clip"]]
        v = np.rint(r["peak"]*pair/np.max(abs(pair)))
        mixed = motion+(v if r["mode"] == "paired" else v[:, [0, 0]])
        if digest(mixed.astype("<i2")) != r["sha256"]:
            raise ValueError("evaluation drift")
        delta = score(render(mixed, flags, quiet, models[k]), v[:, 0])-r["baseline"]
        rows.append(dict(mode=r["mode"], sha256=r["sha256"], delta=delta, met=bool(delta >= -.3),
                         previous=r["results"]["weighted"]["delta"]))
    if len(rows) != 64:
        raise ValueError("coverage")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", nargs=2, type=Path)
    args = parser.parse_args()
    check()
    calibration, models = [], {}
    for case, folder, raw, _ in cases((5, 13)):
        x = raw[3*RATE:4*RATE, 0].astype(float)
        flags = activity(folder, 3)
        level = calibrate(x, flags)
        if not level or flags.sum() != 73:
            raise ValueError("missing active calibration")
        calibration.append(dict(case=case["case"], frames=int(flags[1:-1].sum()),
                                sha256=digest(x.astype("<i2")), background=level))
        models[case["case"]] = partial(Prior, background=level)
    result = evaluate(models, *args.validation) if args.validation else development(models)
    print(json.dumps(dict(result, calibration=calibration), allow_nan=False))
