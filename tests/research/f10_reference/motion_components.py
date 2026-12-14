"""FE-F10-67: apply mixed-input W gains separately to known components."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from array_motion import evidence, windows, Weighted
from online import RATE, WINDOW, activity, cases, estimate, observation, powers, score, spectrum


def split(motion, speech, flags, quiet):
    mixed = motion+speech
    if not np.isfinite(mixed).all() or abs(mixed).max() > 32767:
        raise ValueError("mixture")
    state = Weighted(quiet, "mean")
    padded = np.pad(mixed, ((0, 160), (0, 0))).reshape(-1, 160, 2)
    components = np.pad(np.stack((motion[:, 0], speech[:, 0])), ((0, 0), (160, 160)))
    result = np.zeros_like(components, dtype=float)
    outputs, protected = [], 0
    if len(flags) != len(padded):
        raise ValueError("activity")
    mid = slice(20, 68)
    for i, (hop, active) in enumerate(zip(padded, flags)):
        pair = np.vstack((state.previous, hop))
        outputs.append(state.process(hop, active))
        segment = slice(160*i, 160*i+320)
        z = np.fft.rfft(components[:, segment]*WINDOW)
        if active:
            protected += int(not state.band[mid].any())
            noise = np.maximum(estimate(state.history, "mean")-quiet, 0)
            power = abs(np.fft.rfft(pair[:, 0]*WINDOW))**2
            gain = np.maximum(.5, power/np.maximum(power+noise, 1e-15))
            total = power[mid].sum()
            gain[mid] = max(.5, (total-noise[mid].sum())/max(total, 1e-15))
            z[:, state.band] *= gain[state.band]
        result[:, segment] += np.fft.irfft(z)*WINDOW
    y = np.concatenate(outputs[1:])
    n, s = result[:, 160:-160]
    error = abs(y-n-s).max()
    if not np.isfinite(error) or error > 1e-8:
        raise ValueError("reconstruction")
    return y, n, s, error, protected


def measure(motion, speech, flags, quiet, prior):
    y, n, s, error, count = split(motion, speech, flags, quiet)
    x, v = motion[:, 0], speech[:, 0]
    base = score(x+v, v)
    delta = score(y, v)-base
    if not np.isfinite(delta) or abs(delta-prior["delta"]) > 1e-10 or bool(delta >= -.3) != prior["met"]:
        raise ValueError("W drift")
    return dict(delta=delta, met=prior["met"], noise_only=score(n+v, v)-base,
                speech_only=score(x+s, v)-base, noise_db=10*np.log10((n@n)/(x@x)),
                speech_db=10*np.log10((s@s)/(v@v)), error=error, protected=count)


def run(ami, arrays):
    local = evidence("25.results", "e4785676f49cc73278d79fd59182a60f72b3dbe7d96c950783428a5f6268813b")["W"]["rows"]
    public = evidence("46.results", "25a2fe4708255dc68145891b124e4e33e967e7560f633691f22590db6a75eeb9")["evaluation"]["rows"]
    lock = evidence("45_INPUTS", "a7c18f71234f9f871f99cd49f2db816d572f693234ea6243ef3228a2babe9fbf")
    records = {c["case"]: (p, m.astype(float, order="F")) for c, p, m, _ in cases((1, 2, 5, 9, 10, 13))}
    dev, evaluation, drops = [], [], []
    for row in local:
        k, start = row["case"], row["start"]
        folder, raw = records[k]
        quiet = estimate(observation(records[k-4][1][4*RATE:5*RATE], spectrum, "mean"), "mean")
        flags = activity(folder, start)
        motion = raw[start*RATE:(start+1)*RATE]
        zero = np.zeros_like(motion)
        y, _, blank, _, _ = split(motion, zero, flags, quiet)
        if blank.any() or split(zero, motion, flags, quiet)[1].any():
            raise ValueError("component leakage")
        drop = 10*np.log10(powers(motion[:, 0])/powers(y))
        if not np.allclose(drop, row["drop"], atol=1e-10, rtol=0):
            raise ValueError("motion drift")
        drops.append(dict(case=k, start=start, drop=drop.tolist()))
        t = 8 if start == 5 else 9
        original = records[k-3][1][t*RATE:(t+1)*RATE, 0]
        z = np.fft.rfft(original)
        z[:1000] = z[3400:] = 0
        filtered = np.fft.irfft(z)
        filtered *= max(abs(original))/max(abs(filtered))
        for prior in row["trials"]:
            near = original if prior["kind"] == "original" else filtered
            speech = prior["scale"]*np.column_stack((near, np.pad(near, (prior["lag"], 0))[:RATE]))
            dev.append(dict(case=k, start=start, kind=prior["kind"], scale=prior["scale"],
                            lag=prior["lag"], **measure(motion, speech, flags, quiet, prior)))
    clips = {info["sha256"]: audio[:RATE] for info, audio in windows(ami, arrays, lock["audio"])
             if audio is not None}
    for row in public:
        k = row["case"]
        folder, raw = records[k]
        quiet = estimate(observation(records[k-4][1][4*RATE:5*RATE], spectrum, "mean"), "mean")
        motion = raw[5*RATE:6*RATE]
        pair = clips[row["clip"]]
        near = np.rint(row["peak"]*pair/np.max(abs(pair)))
        speech = near if row["mode"] == "paired" else near[:, [0, 0]]
        if hashlib.sha256((motion+speech).astype("<i2").tobytes()).hexdigest() != row["sha256"]:
            raise ValueError("input drift")
        evaluation.append(dict(case=k, mode=row["mode"], clip=row["clip"], peak=row["peak"],
                               **measure(motion, speech, activity(folder, 5), quiet, row["results"]["weighted"])))
    if (len(dev), len(evaluation), len(drops)) != (48, 64, 4):
        raise ValueError("coverage")
    return dict(development=dev, evaluation=evaluation, drops=drops)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ami", type=Path)
    parser.add_argument("arrays", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.ami, args.arrays), allow_nan=False))
