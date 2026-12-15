"""Development-only causal sparse echo prediction and stereo suppression."""
import argparse
import json
from pathlib import Path

import numpy as np

from .f10_common_replay import align, cases, digest, gate, measure

HOP = 160
UPDATE = 8 * HOP
HISTORY = 4 * UPDATE
MAX_LAG = 1536


def estimate(x, ref):
    """Fit both channels to past data only. ref includes the lag prefix."""
    r = np.diff(ref.astype(float))
    y = np.diff(x.astype(float), axis=0)
    size = len(y)
    energy = np.cumsum(np.r_[0., r*r])
    norm = np.maximum(energy[size:] - energy[:-size], 0.)
    if norm[-1] < 1e6:
        return []
    spectrum = np.fft.rfft(r, 8192)
    result = []
    for channel in range(2):
        error = y[:, channel].copy()
        for _ in range(8):
            cross = np.fft.irfft(spectrum*np.fft.rfft(error, 8192).conj())[:MAX_LAG+1]
            score = abs(cross)/np.sqrt(np.maximum(norm, 1.)*(error@error+1.))
            j = int(np.argmax(score))
            if score[j] < 0.12 or norm[j] < 1e6:
                break
            coeff = np.clip(cross[j]/norm[j], -2., 2.)
            result.append((channel, MAX_LAG-j, coeff))
            error -= coeff*r[j:j+size]
    return result


def cancel(mic, ref):
    result = mic.astype(float)
    taps = []
    for pos in range(0, len(ref), UPDATE):
        if pos >= HISTORY+MAX_LAG:
            new = estimate(mic[pos-HISTORY:pos], ref[pos-HISTORY-MAX_LAG:pos])
            if new:
                taps = new
        end = min(pos+UPDATE, len(ref))
        for channel, delay, coeff in taps:
            result[pos:end, channel] -= coeff*ref[pos-delay:end-delay]
    return result


def suppress(pair):
    out = np.empty(len(pair))
    mid_power = side_power = 0.
    gain = 1.
    for i in range(0, len(pair), HOP):
        a, b = pair[i:i+HOP].T
        mid, side = (a+b)/2, (a-b)/2
        mid_power = 0.94*mid_power + 0.06*(mid@mid)
        side_power = 0.94*side_power + 0.06*(side@side)
        ratio = side_power/(1+mid_power)
        coherence = max(a[2:-2] @ b[j:j+len(a)-4] for j in range(5))
        coherence /= np.sqrt((a@a)*(b@b)+1.)
        target = np.clip((0.095-ratio)/0.05, 0.025, 1.)
        if coherence > 0.95:
            target = 1.
        alpha = 0.7 if target > gain else 0.25
        next_gain = gain + alpha*(target-gain)
        out[i:i+HOP] = mid*np.linspace(gain, next_gain, len(a))
        gain = next_gain
    return out


def spectral(pair):
    hop = 256
    window = np.sin(np.pi*(np.arange(2*hop)+0.5)/(2*hop))
    previous = np.zeros((hop, 2))
    tail = np.zeros(hop)
    out = np.zeros(len(pair))
    noise = np.zeros(hop+1)
    hold = 0
    for i in range(0, len(pair), hop):
        block = pair[i:i+hop]
        frame = np.vstack((previous, block))
        previous = block
        a, b = frame.T
        mid = np.fft.rfft(window*(a+b)*0.5)
        side = np.fft.rfft(window*(a-b)*0.5)
        noise = 0.9*noise+0.1*abs(side)**2
        ratio = (abs(side)**2).sum()/((abs(mid)**2).sum()+1.)
        hold = 20 if ratio < 0.05 else max(0, hold-1)
        coherence = max(a[2:-2] @ b[j:j+len(a)-4] for j in range(5))
        coherence /= np.sqrt((a@a)*(b@b)+1.)
        if coherence > 0.96 or ratio < 0.005:
            gain = 1.
        elif hold:
            gain = np.maximum(0.05, 1.-2*noise/(abs(mid)**2+1.))
        else:
            gain = 0.025
        samples = np.fft.irfft(mid*gain)*window
        out[i:i+hop] = samples[:hop]+tail
        tail = samples[hop:]
    return out


def render(mic, ref, stage):
    pair = cancel(mic, ref) if stage else mic.astype(float)
    if stage == 3:
        out = spectral(pair)
    else:
        out = suppress(pair) if stage == 2 else pair.mean(axis=1)
    if not np.isfinite(out).all():
        raise ValueError("nonfinite")
    return np.clip(np.rint(out), -32768, 32767).astype("<i2")


def evaluate(stage):
    rows = {}
    for seed in (484, 485, 486):
        group = {}
        gain = None
        for name, mic, ref, speech in cases(seed):
            y = render(mic, ref, stage)
            if name == "clean":
                lag = align(y, speech)
            row, gain = measure(name, mic, y, speech, lag, gain)
            row.update(lag=lag, input=digest(mic.tobytes()+ref.tobytes()))
            group[name] = row
            if seed == 486:
                mic[1:, 1] = np.rint(0.9*mic[:-1, 0])
                mic[0, 1] = 0
                y = render(mic, ref, stage)
                side, _ = measure("mixed", mic, y, speech, lag, gain)
                return rows, side
        rows[str(seed)] = group


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    original = json.loads(args.baseline.read_text())["rows"]
    data, failures, angle = {}, {}, {}
    for stage, name in enumerate(("mean", "sparse", "spatial", "spectral")):
        data[name], angle[name] = evaluate(stage)
        for key in ("A", "MDF", "NLMS", "sparse"):
            if key == name or key not in original and key not in data:
                continue
            base = original.get(key, data.get(key))
            for seed, group in data[name].items():
                for case, row in group.items():
                    if row["input"] != base[seed][case]["input"]:
                        raise ValueError("input mismatch")
            errors = gate(data[name], base)
            if angle[name]["relative_db"] < -1:
                errors.append(["486", "off-axis"])
            failures[name+"/"+key] = errors
    args.result.write_text(json.dumps(dict(rows=data, failures=failures, angle=angle),
                                     indent=2, sort_keys=True, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
