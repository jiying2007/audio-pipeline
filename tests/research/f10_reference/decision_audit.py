"""FE-F10-97: standalone frame audit for the frozen #95 candidate."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

import paired_training as triple
import two_bursts as bursts
import union_retest as adjacent
from follow_motion import WINDOW, correlation


def conditions(payload, mid, upper):
    packets = np.frombuffer(payload, dtype=np.uint8).reshape(-1, 1281)
    if not np.all(packets[:, 0] == 1):
        raise ValueError("inactive fixture")
    raw = packets[:, 1:].copy().view("=f4").reshape(-1, 2).astype(float)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(raw, ((160, 0), (0, 0))), 320, axis=0)[::160]
    peak, sign = np.array([correlation(f.T) for f in frames]).T
    spec = abs(np.fft.rfft(frames[:, 0]*WINDOW))**2
    level = spec[:, 20:68].sum(1)
    high = spec[:, 68:150].sum(1)

    def test(n):
        end = np.arange(1, len(frames)+1)
        start = np.maximum(0, end-n)

        def mean(x):
            sums = np.r_[0., np.cumsum(x)]
            return (sums[end]-sums[start])/(end-start)

        w = mean(peak)
        agree = abs(mean(sign))*np.sqrt(np.maximum(0., w))
        return (np.maximum(w, agree) >= 1/np.sqrt(2.),
                mean(level) > 2*mid*np.maximum(1., mean(high)/upper))

    w, p = test(101)
    s, h = test(10)
    return (8*w+4*p+2*s+h).tolist()


def votes(bits, depth):
    # Mark intervals by their preceding consecutive qualifying frames.
    out = [1 if b & 8 else 2 if b & 4 or b == 3 else 0 for b in bits]
    hold = False
    for i, b in enumerate(bits):
        if b & 4 == 0 or b & 3 == 3:
            hold = False
        if not hold and i >= 9 and all(z in (4, 12) for z in bits[i-9:i+1]):
            out[i] = 0
            hold = i+1 >= depth and all(z in (4, 12) for z in bits[i+1-depth:i+1])
        if hold:
            out[i] = 0
    return out


def check():
    for n in (9, 10, 18, 19):
        for code in (4, 12):
            for last in (5, 6, 13, 14):
                seq = [code]*n+[last]
                a, b = [votes(seq, depth) for depth in (10, 19)]
                if (a != b) != (10 <= n < 19) or (b[-1] == 0) != (n == 19):
                    raise ValueError("transition")
                if b[:-1] != [1 if code == 12 else 2]*9+[0]*(n-9):
                    raise ValueError("release boundary")
                for reset in (0, 7, 8, 15):
                    if votes(seq+[reset, last], 19)[-1] == 0:
                        raise ValueError("reset")


def run(control, candidate):
    fixed = triple.evidence("95.results", "060c5c7ca382a957e4a96efca647fdc7b9c61dbf93bef318e9ddf75941025b58")
    records = []

    def execute(program, data):
        p = subprocess.run([program], input=data, capture_output=True, check=True, timeout=30)
        y = np.frombuffer(p.stdout, dtype="=f4").reshape(-1, 161)
        if p.stderr or not np.isfinite(y).all():
            raise ValueError("probe")
        return y

    def observe(quiet, mid, high, payload):
        data = quiet.astype("=f4").tobytes()+np.array([mid, high], dtype="=f8").tobytes()+payload
        y = execute(candidate, data)
        bits = conditions(payload, mid, high)
        before, after = votes(bits, 10), votes(bits, 19)
        if not np.array_equal(y[:, 160], after):
            raise ValueError(("vote drift", len(records), np.flatnonzero(y[:, 160] != after).tolist()))
        records.append(dict(sha256=hashlib.sha256(data).hexdigest(), frames=len(bits),
                            difference=[i for i, (x, z) in enumerate(zip(before, after)) if x != z],
                            output=hashlib.sha256(y.tobytes()).hexdigest()))
        return data, y, bits

    def short(_, pair, quiet, mid, high):
        hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
        data, y, bits = observe(quiet, mid, high, b"".join(bytes([1])+hop.tobytes() for hop in hops))
        ref = execute(control, data)
        removed = [i for i, b in enumerate(bits) if b & 4 and not y[i, 160]]
        return [v[1:, :160].astype(float).ravel() for v in (ref, y)], removed

    def long(_, quiet, mid, high, payload):
        _, y, _ = observe(quiet, mid, high, payload)
        return y[1:, :160].astype(float).reshape(3, -1), y[1:, 160].reshape(3, 100)

    old = adjacent.play, triple.play, bursts.play
    adjacent.play, triple.play, bursts.play = short, long, long
    try:
        for k in ("single", "adjacent"):
            result = adjacent.run([], k == "single")
            for group in result.values():
                for row in group:
                    row["removed"] = row.pop("added")
            if result != fixed[k]:
                raise ValueError(k)
        if triple.run([]) != fixed["triple"] or bursts.run([]) != fixed["bursts"]:
            raise ValueError("long streams")
    finally:
        adjacent.play, triple.play, bursts.play = old
    if len(records) != 460:
        raise ValueError("coverage")
    return dict(records=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    check()
    print(json.dumps(run(args.control, args.candidate), allow_nan=False))
