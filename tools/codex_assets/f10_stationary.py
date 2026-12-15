"""FE-F10-493 development-only stationary background limiter."""
import argparse
from collections import deque
import json
from pathlib import Path

import numpy as np

from .f10_causal_fit import check, output_pcm
from .f10_common_replay import FS, N, cases, digest, gate, measure, pcm
from .f10_sparse_replay import render


def limit(y, ref, robust=False):
    if len(y) != len(ref) or len(y) % 256:
        raise ValueError("unaligned")
    result = np.empty(len(y))
    history = deque(maxlen=32)
    gain = 1.
    window = np.hanning(256)
    for i in range(0, len(y), 256):
        block = y[i:i+256].astype(float)
        power = abs(np.fft.rfft(block*window))**2
        crest = power.max()/max(1., power.sum())
        if np.any(ref[i:i+256]) or not power.sum() or (not robust and crest >= 0.3):
            history.clear()
        else:
            history.append((block@block, crest))
        steady = False
        if len(history) == 32:
            energies, peaks = np.sort(history, axis=0).T
            trim = 3 if robust else 0
            steady = (energies[-1-trim] < 10**0.4*energies[trim] and
                      (not robust or (peaks[15]+peaks[16])*0.5 < 0.3))
        target = gain+0.2*(0.2-gain) if steady else 1.
        result[i:i+256] = block*np.linspace(gain, target, 256)
        gain = target
    return output_pcm(result)


def extra(seed):
    rng = np.random.default_rng(seed)
    t = np.arange(N)/FS
    phase = 2*np.pi*((86+24*(seed-493))*t+1.5*t*t)
    u = rng.normal(0, 1, N)
    for i in range(1, N):
        u[i] += 0.92*u[i-1]
    background = 130*u+sum(270*np.sin(k*phase) for k in (1, 2, 4, 7))
    pair = background[:, None]+rng.normal(0, 40, (N, 2))
    _, _, ref, s = next(cases(seed))
    vowel = sum(1300*np.sin(2*np.pi*177*k*t)/k for k in range(1, 9))
    yield "common", pcm(pair), ref, np.zeros(N)
    yield "mixed", pcm(pair+s[:, None]), ref, s
    yield "vowel", pcm(np.column_stack((vowel, vowel))), ref, vowel


def evaluate(mic, ref, s, name, robust):
    original = render(mic, ref, 3)
    data = {}
    for key, y in (("old", original), ("new", limit(original, ref, robust))):
        row, _ = measure("mixed" if name == "vowel" else name, mic, y, s, 256, 1.)
        row.update(input=digest(mic.tobytes()+ref.tobytes()), lag=256)
        data[key] = row
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--robust", action="store_true")
    args = parser.parse_args()
    blob = args.baseline.read_bytes()
    if digest(blob) != "2ac2d3804a272210ecfb311b1bdb65b8fccbe9919e84e5129fdfc1b6df2aea4b":
        raise ValueError("488 mismatch")
    previous = json.loads(blob)["rows"]["spectral"]
    rows, additional = {}, {}
    for seed in previous:
        rows[seed] = {}
        for name, mic, ref, s in cases(int(seed)):
            pair = evaluate(mic, ref, s, name, args.robust)
            if pair["old"] != previous[seed][name]:
                raise ValueError("baseline mismatch")
            rows[seed][name] = pair["new"]
    failures = gate(rows, previous)
    _, mic, ref, s = next(cases(486))
    mic[1:, 1] = np.rint(0.9*mic[:-1, 0])
    mic[0, 1] = 0
    angle = evaluate(mic, ref, s, "mixed", args.robust)
    if angle["new"]["relative_db"] < -1:
        failures.append([486, "off-axis"])
    for seed in (493, 494):
        additional[seed] = {}
        for name, mic, ref, s in extra(seed):
            pair = evaluate(mic, ref, s, name, args.robust)
            additional[seed][name] = pair
            for reason in check(pair["new"], pair["old"], 3):
                failures.append([seed, name, reason])
    result = dict(rows=rows, angle=angle, additional=additional, failures=failures)
    if args.robust:
        result["robust"] = True
    args.result.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
