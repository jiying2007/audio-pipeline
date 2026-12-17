"""FE-F10-498 frozen cascade and synthetic speech restart controls."""
import argparse
from collections import deque
import json
from pathlib import Path

import numpy as np

from .f10_causal_fit import BASE, check, correct, output_pcm
from .f10_common_replay import FS, N, cases, digest, gate, measure, pcm
from .f10_dense_replay import diffuse
from .f10_onset_eval import failures, score, verify
from .f10_sparse_replay import cancel, spectral
from .f10_stationary import extra, limit

DENSE = "edc02a70e40e9bfa87a9ad881f7fc56628236ad733b3e3d8650b1a8ef76048e7"
NOISE = "6868cf4a9fd74ab4463196a5342dff45894bd946a4440bc451915e0fc08c9877"


def front(mic, ref):
    if len(mic) != len(ref) or mic.shape != (len(ref), 2) or len(ref) % 256:
        raise ValueError("input shape")
    residual = correct(cancel(mic, ref), ref, mic, True, 24)
    return output_pcm(spectral(residual))


def transitions(seed):
    bg = next(extra(seed))[1]
    target = np.zeros(N)
    rng = np.random.default_rng(seed+1000)
    t = np.arange(FS)/FS
    for start, level in ((2, 2100), (5, 480)):
        phase = 2*np.pi*(151*t+85*t*t)
        source = np.sin(phase)+0.45*np.sin(3*phase)+0.12*rng.normal(size=FS)
        target[start*FS:(start+1)*FS] = level*np.minimum(1, t/0.03)*source
    return pcm(bg+target[:, None]), np.zeros(N, "<i2"), target


def restart(seed, processor, extra_delay=0, *, spatial=False):
    mic, ref, target = transitions(seed)
    base = front(mic, ref)
    new = processor(base, ref, *([mic] if spatial else []))
    data = []
    for t in (2, 5):
        old, candidate = [score(y, target, t*FS, (t+1)*FS) for y in (base, new[extra_delay:])]
        data.append(dict(start=t, old=old, new=candidate, failures=failures(old, candidate)))
    return data


def evaluate(folder, processor, extra_delay=0, *, spatial=False):
    sources = {}
    for n, expected in ((490, BASE), (495, DENSE), (496, NOISE)):
        path = folder/("FE_F10_%d.results.json" % n)
        verify(path, expected)
        sources[n] = json.loads(path.read_bytes())
    rows, original, errors = {}, {}, []
    for seed in (484, 485, 490, 491, 493, 494):
        batch = cases(seed) if seed < 490 else diffuse(seed) if seed < 493 else extra(seed)
        key = str(seed)
        group = rows[key] = {}
        if seed < 490:
            original[key] = {}
        for name, mic, ref, s in batch:
            base = front(mic, ref)
            if seed < 493:
                expected = sources[495]["rows"][key][name]
                old = sources[490]["rows"][key][name]["old"]
            else:
                expected = old = sources[496]["additional"][key][name]["old"]
            if digest(base.tobytes()) != expected["sha256"]:
                raise ValueError("front drift")
            y = processor(base, ref, *([mic] if spatial else []))
            lag = 256+extra_delay
            row, _ = measure("mixed" if name == "vowel" else name, mic, y, s, lag, 1.)
            row.update(input=digest(mic.tobytes()+ref.tobytes()), lag=lag)
            group[name] = row
            if row["input"] != old["input"]:
                raise ValueError("input drift")
            if seed < 490:
                original[key][name] = old
            else:
                for reason in check(row, old, 3):
                    errors.append([seed, name, reason])
        print(seed, "measured", flush=True)
    errors.extend(gate({k: rows[k] for k in original}, original))
    _, mic, ref, s = next(cases(486))
    mic[1:, 1] = np.rint(0.9*mic[:-1, 0])
    mic[0, 1] = 0
    angled = processor(front(mic, ref), ref, *([mic] if spatial else []))
    angle, _ = measure("mixed", mic, angled, s, 256+extra_delay, 1.)
    if angle["relative_db"] < -1:
        errors.append([486, "off-axis"])
    controls = {k: restart(k, processor, extra_delay, spatial=spatial) for k in (498, 499)}
    for seed, views in controls.items():
        for view in views:
            errors.extend([seed, view["start"], reason] for reason in view["failures"])
    return dict(rows=rows, angle=angle, controls=controls, failures=errors)


def protected(y, ref, pending=False):
    """Bypass through the 31 hops after a trigger, until history is full again."""
    if len(y) != len(ref) or len(y) % 256:
        raise ValueError("unaligned")
    filtered = y.copy()
    past = deque(maxlen=32)
    taper = np.hanning(512)
    start = 0
    for i in range(256, len(y), 256):
        spectrum = abs(np.fft.rfft(y[i-256:i+256]*taper))**2
        if len(past) == 32:
            baseline = np.mean(past, axis=0)
            if np.any(spectrum > np.maximum(12*baseline, 0.01*baseline.sum())):
                filtered[start:i] = limit(y[start:i], ref[start:i], True)
                if pending:
                    filtered[i-256:i] = y[i-256:i]
                start = i+256
        past.append(spectrum)
    filtered[start:] = limit(y[start:], ref[start:], True)
    if pending:
        return np.pad(filtered, (256, 0))[:len(y)]
    return filtered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("result", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--protect", action="store_true")
    mode.add_argument("--pending", action="store_true")
    args = parser.parse_args()
    processor = protected if args.protect else lambda y, r: limit(y, r, True)
    if args.pending:
        processor = delayed
    result = evaluate(args.folder, processor, 256 if args.pending else 0)
    if args.pending:
        result["pending_samples"] = 256
    if args.protect:
        result["protect"] = True
    args.result.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


def delayed(y, ref):
    return protected(y, ref, True)


if __name__ == "__main__":
    main()
