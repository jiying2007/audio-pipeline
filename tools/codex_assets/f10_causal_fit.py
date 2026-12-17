"""FE-F10-491 causal FIR fit on calibration history, never on the next block."""
import argparse
import json
from pathlib import Path

import numpy as np

from .f10_common_replay import cases, digest, measure
from .f10_dense_replay import diffuse
from .f10_sparse_replay import MAX_LAG, UPDATE, cancel, spectral

BASE = "285284638b05282ecb24d657ba303697040d18aaac82ef9b27520b6c0e2db796"


def fit(ref, residual, smooth=False, steps=8):
    """Two real filters packed in one complex vector, sharing a real operator."""
    n = len(ref)
    if residual.shape != (n, 2) or n <= MAX_LAG:
        raise ValueError("training dimensions")
    x = np.fft.fft(ref)
    power = abs(x)**2
    ridge = 0.001*power.mean()
    if ridge == 0:
        return np.zeros((MAX_LAG+1, 2))

    def transpose(signal):
        # Discard circular wrap in both the forward operator and its adjoint.
        signal[:MAX_LAG] = 0
        return np.fft.ifft(x.conj()*np.fft.fft(signal))[:MAX_LAG+1]

    denominator = power+ridge
    if smooth:
        denominator = np.convolve(np.pad(power, 8, mode="wrap"), np.ones(17)/17,
                                  mode="valid")+0.03*power.mean()

    def precondition(v):
        return np.fft.ifft(np.fft.fft(v, n)/denominator)[:MAX_LAG+1]

    h = np.zeros(MAX_LAG+1, complex)
    error = transpose(residual[:, 0]+1j*residual[:, 1])
    direction = precondition(error)
    product = np.vdot(error, direction).real
    for _ in range(steps):
        if product <= 1e-20:
            break
        projected = np.fft.ifft(x*np.fft.fft(direction, n))
        normal = transpose(projected)+ridge*direction
        step = product/np.vdot(direction, normal).real
        h += step*direction
        error -= step*normal
        z = precondition(error)
        new_product = np.vdot(error, z).real
        direction = z+(new_product/product)*direction
        product = new_product
    return np.column_stack((h.real, h.imag))


def correct(residual, ref, raw=None, smooth=False, steps=8):
    length = 8*UPDATE
    source = residual if raw is None else raw.astype(float)
    output = residual.copy()
    for pos in range(length+UPDATE, len(ref), UPDATE):
        left = pos-UPDATE
        right = min(pos+UPDATE, len(ref))
        history = ref[left-length:left]
        if not np.any(history):
            continue
        impulse = fit(history, source[left-length:left], smooth, steps)
        wave = ref[left-MAX_LAG:right]
        prediction = np.fft.irfft(np.fft.rfft(wave, 4096)[:, None] *
                                  np.fft.rfft(impulse, 4096, axis=0),
                                  axis=0)[MAX_LAG:len(wave)]
        old = residual[left:pos]
        if np.sum((source[left:pos]-prediction[:UPDATE])**2) <= 0.5*np.sum(old**2):
            output[pos:right] = source[pos:right]-prediction[UPDATE:]
    return output


def output_pcm(samples):
    if not np.isfinite(samples).all():
        raise ValueError("nonfinite")
    return np.clip(np.rint(samples), -32768, 32767).astype("<i2")


def check(row, baseline, margin):
    reasons = []
    if row["input"] != baseline["input"]:
        raise ValueError("input drift")
    if row["silent"] or row["clips"] > baseline["clips"]:
        reasons.append("invalid")
    if "sisdr" in row:
        for key, limit in (("sisdr", 0.3), ("relative_db", 1.)):
            if row[key] < baseline[key]-limit:
                reasons.append(key)
    elif row["corrected_db"] < baseline["corrected_db"]+margin:
        reasons.append("residual")
    return reasons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--parallel-fit", action="store_true")
    parser.add_argument("--smooth", action="store_true")
    parser.add_argument("--steps", type=int, choices=(8, 24), default=8)
    args = parser.parse_args()
    blob = args.baseline.read_bytes()
    if digest(blob) != BASE:
        raise ValueError("490 mismatch")
    previous = json.loads(blob)["rows"]
    rows, failures = {}, []
    for seed in (484, 485, 490, 491):
        group = rows[seed] = {}
        origin = previous[str(seed)]
        for name, mic, ref, speech in (cases(seed) if seed < 490 else diffuse(seed)):
            raw = mic if args.parallel_fit else None
            y = output_pcm(spectral(correct(cancel(mic, ref), ref, raw, args.smooth, args.steps)))
            row, _ = measure(name, mic, y, speech, 256, 1.)
            row.update(input=digest(mic.tobytes()+ref.tobytes()), lag=256)
            group[name] = row
            for reason in check(row, origin[name]["old"], 3 if seed >= 490 else 0):
                failures.append([seed, name, reason])
        if seed < 490 and max(group[k]["corrected_db"]-origin[k]["old"]["corrected_db"]
                              for k in ("noise", "motor", "echo")) < 1:
            failures.append([seed, "gain<1dB"])
        print(seed, "measured", flush=True)
    data = dict(rows=rows, failures=failures, base=BASE)
    if args.parallel_fit:
        data["parallel_fit"] = True
    if args.smooth:
        data["smooth"] = True
    if args.steps != 8:
        data["steps"] = args.steps
    args.result.write_text(json.dumps(data,
                                     indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
