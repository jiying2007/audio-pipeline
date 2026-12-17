"""FE-F10-83: paired calibrations on identical three-second active streams."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from channel_stress import fixtures, variants
from follow_motion import RATE, WINDOW, activity, calibrate, cases, digest, evidence
from online import powers, score


def play(programs, quiet, mid, high, payload):
    data = quiet.astype("=f4").tobytes()+np.array([mid, high], dtype="=f8").tobytes()+payload
    raw = None
    for exe in programs:
        p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
        if p.stderr or (raw is not None and raw != p.stdout):
            raise ValueError("build drift")
        raw = p.stdout
    frames = np.frombuffer(raw, dtype="=f4").reshape(301, 161)
    if not np.isfinite(frames).all() or not np.isin(frames[:, 160], [0, 1, 2]).all():
        raise ValueError("invalid output")
    return frames[1:, :160].astype(float).reshape(3, RATE), frames[1:, 160].reshape(3, 100)


def packed(pair):
    if abs(pair).max() > 32767 or not np.isfinite(pair).all():
        raise ValueError("invalid mix")
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(301, 320)
    return b"".join(bytes([1])+frame.tobytes() for frame in hops)


def run(programs):
    old = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    prior = evidence("82.results", "79480dda3ffc2e2b2f22970ebc919f61323b66907a7ce9a9becc5c32642872fb")["development"]
    controls = {r["sha256"] for r in prior["rows"]}
    records = {c["case"]: (p, m) for c, p, m, _ in cases((5, 13))}
    rows, pure = [], []
    for k, start, motion, _, quiet, original, filtered in fixtures():
        if start != 5:
            continue
        folder, raw = records[k]
        if not all(activity(folder, t).all() for t in range(5, 8)):
            raise ValueError("inactive test window")
        noise = raw[5*RATE:8*RATE].astype(float)
        if not np.array_equal(motion, noise[:RATE]):
            raise ValueError("window mismatch")
        inputs = [(None, packed(noise), None, None)]
        for kind, voice in (("original", original), ("mid", filtered)):
            for scale in (1, .5):
                v = scale*voice
                for mode, second in variants(v):
                    speech = np.column_stack((v, second))
                    controls.remove(digest((motion+speech).astype("<f8")))
                    pair = noise.copy()
                    pair[RATE:2*RATE] += speech
                    inputs.append((dict(kind=kind, scale=scale, mode=mode), packed(pair), v,
                                   score(pair[RATE:2*RATE, 0], v)))
        background = powers(noise[2*RATE:, 0])
        for t in (3, 4):
            x = raw[t*RATE:(t+1)*RATE, 0].astype(float)
            flags = activity(folder, t)
            mid = calibrate(x, flags)
            selected = np.lib.stride_tricks.sliding_window_view(x, 320)[::160][flags[1:-1]]
            high = float((abs(np.fft.rfft(selected*WINDOW)[:, 68:150])**2).sum(1).mean())
            key = digest(x.astype("<i2"))
            if t == 3:
                if dict(case=k, sha256=key, frames=len(selected), background=mid, high=high) not in old["calibration"]:
                    raise ValueError("early calibration")
            elif not any(r["case"] == k and (r["train"], r["mid"], r["high"]) == (key, mid, high)
                         for r in prior["drops"]):
                raise ValueError("original calibration")
            for label, payload, target, base in inputs:
                y, votes = play(programs, quiet, mid, high, payload)
                record = dict(case=k, train=t, sha256=hashlib.sha256(payload).hexdigest())
                if label is None:
                    reference = y[0]
                    drop = [10*np.log10(powers(x)/powers(z)) for x, z in zip(noise[:, 0].reshape(3, RATE), y)]
                    pure.append(dict(record, drop=np.array(drop).tolist()))
                    continue
                if not np.array_equal(reference[:-160], y[0, :-160]):
                    raise ValueError("future leak")
                delta = score(y[1], target)-base
                rows.append(dict(record, **label, delta=delta, met=bool(delta >= -.3),
                                 after=(10*np.log10(background/powers(y[2]))).tolist(),
                                 counts=[np.bincount(w.astype(int), minlength=3).tolist() for w in votes]))
    for group, n in ((rows, 64), (pure, 2)):
        sets = [{(r["case"], r["sha256"]) for r in group if r["train"] == t} for t in (3, 4)]
        if len(group) != 2*n or sets[0] != sets[1] or len(sets[0]) != n or controls:
            raise ValueError("paired coverage")
    return dict(rows=rows, pure=pure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", nargs=2, type=Path)
    print(json.dumps(run(parser.parse_args().programs), allow_nan=False))
