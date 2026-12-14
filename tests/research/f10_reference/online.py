"""ONLINE-11. Causal, one-hop delayed host reference with stationary calibration."""
from collections import deque
import json

import numpy as np

from motor import (RATE, WINDOW, activity, cases, experiment as baseline, powers,
                   score, spectrum, training_signal)
from stress import REFERENCE


def observation(pair, transform, mode):
    diff = abs(transform(training_signal(pair, True)))**2
    if mode not in ("difference", "average", "band", "subtract", "mean"):
        raise ValueError("unknown observation mode")
    if mode != "difference":
        # Mean of the two microphone powers by the parallelogram identity.
        common = abs(transform((pair[:, 0]+pair[:, 1])/np.sqrt(2)))**2
        mid = slice(20, 68)  # 50 Hz per bin
        diff[..., mid] = (diff[..., mid]+common[..., mid])/2
    return diff


def estimate(history, mode):
    values = np.asarray(history)
    result = np.median(values, axis=0)
    if mode == "mean":
        result[20:68] = values[:, 20:68].mean(axis=0)
    return result


class Spatial:
    def __init__(self, quiet, mode='difference'):
        self.mode = mode
        self.quiet = quiet
        self.history = deque(maxlen=101)
        self.previous = np.zeros((160, 2))
        self.tail = np.zeros(160)
        f = np.fft.rfftfreq(320, 1/RATE)
        self.band = (f >= 1000) & (f < 7500)

    def process(self, hop, active):
        if hop.shape != (160, 2) or not np.isfinite(hop).all():
            raise ValueError("invalid input")
        pair = np.vstack((self.previous, hop))
        self.previous = hop.copy()
        x = np.fft.rfft(pair[:, 0]*WINDOW)
        if active:
            self.history.append(observation(pair, lambda v: np.fft.rfft(v*WINDOW), self.mode))
            noise = np.maximum(estimate(self.history, self.mode)-self.quiet, 0)
            power = abs(x)**2
            gain = np.maximum(0.5, power / np.maximum(power+noise, 1e-15))
            if self.mode in ("band", "subtract", "mean"):
                mid = slice(20, 68)
                total = power[mid].sum()
                estimated = noise[mid].sum()
                if self.mode in ("subtract", "mean"):
                    gain[mid] = max(0.5, (total-estimated) / max(total, 1e-15))
                else:
                    gain[mid] = max(0.5, total / max(total + estimated, 1e-15))
            x[self.band] *= gain[self.band]
        else:
            self.history.clear()
        block = np.fft.irfft(x)*WINDOW
        out = block[:160] + self.tail
        self.tail = block[160:]
        return out


def run(pair, active, quiet, mode='difference'):
    state = Spatial(quiet, mode)
    padded = np.pad(pair, ((0, 160), (0, 0)))
    frames = padded.reshape(-1, 160, 2)
    if len(frames) != len(active):
        raise ValueError("feedback length mismatch")
    out = []
    for hop, flag in zip(frames, active):
        out.append(state.process(hop, flag))
        if not flag and state.history:
            raise ValueError("stale history")
    return np.concatenate(out[1:])


def experiment(mode='difference', alternate_window=False):
    old = json.loads(REFERENCE.with_name("FE_F10_10.results.json").read_text())
    if list(baseline(spatial=True)) != old["development"]["space"]:
        raise ValueError("SPACE-10 changed")
    records = {c["case"]: (folder, mic.astype(float, order="F"))
               for c, folder, mic, _ in cases((1, 2, 5, 9, 10, 13))}
    for k in (5, 13):
        folder, mic = records[k]
        still = records[k-4][1][4*RATE:5*RATE]
        quiet = estimate(observation(still, spectrum, mode), mode)
        motion_start, voice_start = (4, 9) if alternate_window else (5, 8)
        x = mic[motion_start*RATE:(motion_start+1)*RATE]
        active = activity(folder, motion_start)
        y = run(x, active, quiet, mode)
        alternate = x.copy()
        alternate[RATE//2:] = 0
        prefix = RATE//2-160
        if not np.array_equal(y[:prefix], run(alternate, active, quiet, mode)[:prefix]):
            raise ValueError("future input influenced prefix")
        for stop in (0, 50):
            flags = active.copy()
            flags[stop:] = False
            # First disabled hop can still contain the preceding synthesis tail.
            start = stop*160
            if not np.allclose(run(x, flags, quiet, mode)[start:], x[start:, 0], atol=1e-8, rtol=0):
                raise ValueError("stale gain after overlap drained")
        drop = 10*np.log10(powers(x[:, 0])/powers(y))
        near = records[k-3][1][voice_start*RATE:(voice_start+1)*RATE, 0]
        deltas = []
        for scale in (1, 0.5):
            mix = x + scale*near[:, None]
            deltas.append(score(run(mix, active, quiet, mode), near)-score(mix[:, 0].copy(), near))
        result = dict(case=k, active=int(active.sum()), attenuation_db=drop.tolist(),
                      delta_si_sdr_db=deltas, met=bool(min(drop) >= 3 and min(deltas) >= -0.3))
        if mode in ("subtract", "mean"):
            sensitivity = []
            for lag in (1, 2):
                pair = np.column_stack((near, np.pad(near[:-lag], (lag, 0))))
                for scale in (1, .5):
                    mix = x + scale*pair
                    delta = score(run(mix, active, quiet, mode), near)-score(mix[:, 0].copy(), near)
                    sensitivity.append(dict(lag=lag, scale=scale, delta_si_sdr_db=delta))
            result["sensitivity"] = sensitivity
            if mode == "mean":
                result["met"] &= all(d["delta_si_sdr_db"] >= -.3 for d in sensitivity)
        yield result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--mid-average", dest="mode", action="store_const", const="average")
    group.add_argument("--mid-band", dest="mode", action="store_const", const="band")
    group.add_argument("--mid-subtract", dest="mode", action="store_const", const="subtract")
    group.add_argument("--mid-mean", dest="mode", action="store_const", const="mean")
    parser.set_defaults(mode="difference")
    args = parser.parse_args()
    if args.mode != 'difference':
        old = json.loads(REFERENCE.with_name("FE_F10_11.results.json").read_text())
        if list(experiment()) != old["online"]:
            raise ValueError("ONLINE-11 changed")
    if args.mode == "mean":
        previous = json.loads(REFERENCE.with_name("FE_F10_16.results.json").read_text())
        if list(experiment("subtract")) != previous["subtract"]:
            raise ValueError("ONLINE-16S changed")
        report = dict(primary=list(experiment("mean")), alternate=list(experiment("mean", True)),
                      alternate_control=list(experiment("subtract", True)))
    else:
        report = list(experiment(args.mode))
    print(json.dumps(report, allow_nan=False))
