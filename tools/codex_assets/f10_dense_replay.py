"""FE-F10-490 held-back block validation for a dense echo correction."""
import argparse
import json
from pathlib import Path

import numpy as np

from .f10_common_replay import cases, digest, measure, pcm
from .f10_sparse_replay import cancel, spectral, UPDATE, MAX_LAG


def correction(residual, ref):
    """Refit on history only. Validate on the last complete update interval."""
    length = 8*UPDATE
    fft = 4096
    window = np.hanning(fft)
    output = residual.copy()
    for pos in range(length+UPDATE, len(ref), UPDATE):
        begin = pos-UPDATE-length
        cross = np.zeros((fft//2+1, 2), complex)
        energy = np.zeros(fft//2+1)
        for j in range(begin, pos-UPDATE-fft+1, fft//4):
            x = np.fft.rfft(window*ref[j:j+fft])
            y = np.fft.rfft(window[:, None]*residual[j:j+fft], axis=0)
            cross += x.conj()[:, None]*y
            energy += abs(x)**2
        if energy.max() < 1e6:
            continue
        transfer = cross/(energy[:, None]+0.01*energy.mean())
        impulse = np.fft.irfft(transfer, axis=0)[:MAX_LAG+1]
        left = pos-UPDATE
        right = min(pos+UPDATE, len(ref))
        wave = ref[left-MAX_LAG:right]
        prediction = np.fft.irfft(np.fft.rfft(wave, fft)[:, None] *
                                  np.fft.rfft(impulse, fft, axis=0), axis=0)[MAX_LAG:len(wave)]
        old = residual[left:pos]
        if np.sum((old-prediction[:UPDATE])**2) <= 0.5*np.sum(old**2):
            output[pos:right] -= prediction[UPDATE:]
    return output


def diffuse(seed):
    rng = np.random.default_rng(seed)
    _, _, ref, _ = next(c for c in cases(seed) if c[0] == "echo")
    tail = rng.normal(size=1024)*np.exp(-np.arange(1024)/400)
    path = np.r_[np.zeros(128), 0.5, 0.45*tail/np.linalg.norm(tail)]
    echo = np.convolve(ref, path)[:len(ref)]
    pair = np.column_stack((echo, np.r_[0., 0., echo[:-2]]))
    for name, _, _, s in cases(seed):
        if name in ("echo", "double", "weak"):
            yield name, pcm(pair+s[:, None]), ref, s


def evaluate(mic, ref, name, speech, use_dense):
    residual = cancel(mic, ref)
    if use_dense:
        residual = correction(residual, ref)
    y = spectral(residual)
    if not np.isfinite(y).all():
        raise ValueError("nonfinite")
    y = np.clip(np.rint(y), -32768, 32767).astype("<i2")
    row, _ = measure(name, mic, y, speech, 256, 1.)
    row.update(input=digest(mic.tobytes()+ref.tobytes()), lag=256)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    previous = json.loads(args.baseline.read_text())["rows"]["spectral"]
    rows, failures = {}, []
    for seed in (484, 485, 490, 491):
        rows[seed] = {}
        for name, mic, ref, speech in (cases(seed) if seed < 490 else diffuse(seed)):
            old = evaluate(mic, ref, name, speech, False)
            new = evaluate(mic, ref, name, speech, True)
            if seed < 490 and old != previous[str(seed)][name]:
                raise ValueError("488 mismatch")
            rows[seed][name] = dict(old=old, new=new)
            if new["silent"] or new["clips"] > old["clips"]:
                failures.append([seed, name, "invalid"])
            if "sisdr" in new:
                if (new["sisdr"] < old["sisdr"]-0.3 or
                        new["relative_db"] < old["relative_db"]-1):
                    failures.append([seed, name, "speech"])
            elif new["corrected_db"] < old["corrected_db"]+(3 if seed >= 490 else 0):
                failures.append([seed, name, "residual"])
        if seed < 490 and max(rows[seed][k]["new"]["corrected_db"] -
                              rows[seed][k]["old"]["corrected_db"]
                              for k in ("noise", "motor", "echo")) < 1:
            failures.append([seed, "gain<1dB"])
    args.result.write_text(json.dumps(dict(rows=rows, failures=failures),
                                     indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
