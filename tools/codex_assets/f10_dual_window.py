"""F10 development experiments. Frozen index 5, four speakers only."""
import argparse
from collections import deque
import json
from pathlib import Path

import numpy as np

from .f10_band_guard import development
from .f10_causal_fit import output_pcm
from .f10_common_replay import FS, digest, pcm
from .f10_joined import evaluate
from .f10_onset_eval import failures, score, verify
from .f10_sparse_replay import spectral
from .f10_stationary import extra, limit


def bands(power, base, width):
    region = slice(10, 116) if width == 6 else slice(5, 58)
    kernel = np.ones(width)
    energy = np.convolve(power[region], kernel, "valid")
    normal = np.convolve(base[region], kernel, "valid")
    return energy > np.maximum(5*normal, 0.001*base.sum())


def dual(y, ref, union=False, fade=False, immediate=False, trigger=None):
    if len(y) != len(ref) or len(y) % 256:
        raise ValueError("unaligned")
    out = y.copy()
    long_history, short_history = deque(maxlen=32), deque(maxlen=32)
    wide, narrow = np.hanning(512), np.hanning(256)
    start = 0
    previous = False
    for i in range(256, len(y), 256):
        power = abs(np.fft.rfft(y[i-256:i+256]*wide))**2
        short = abs(np.fft.rfft(y[i:i+256]*narrow))**2
        if len(long_history) == 32:
            base = np.mean(long_history, axis=0)
            short_base = np.mean(short_history, axis=0)
            active = bands(short, short_base, 3)
            long_active = bands(power, base, 6)
            if immediate:
                energy = np.convolve(short[5:58], np.ones(3), "valid")
                mean = np.convolve(short_base[5:58], np.ones(3), "valid")
                detected = np.any(active & previous) or np.any(
                    energy > np.maximum(8*mean, 0.001*short_base.sum()))
            elif union:
                detected = np.any(active & previous) or np.any(long_active)
            else:
                detected = np.any(active & long_active[::2])
            previous = active
            if trigger is not None:
                detected = trigger(power, base) or detected
            if detected or np.any(power > np.maximum(12*base, 0.01*base.sum())):
                out[start:i] = limit(y[start:i], ref[start:i], True)
                if fade:
                    segment = slice(i-512, i-256)
                    weight = np.linspace(0., 1., 256)
                    out[segment] = output_pcm((1-weight)*out[segment]+weight*y[segment])
                out[i-256:i] = y[i-256:i]
                start = i+256
        long_history.append(power)
        short_history.append(short)
    out[start:] = limit(y[start:], ref[start:], True)
    return np.pad(out, (512 if fade else 256, 0))[:len(out)]


def compare(archive, folder, process, delay, *, spatial=False):
    path = folder/"FE_F10_506.results.json"
    verify(path, "e628eb2e53474ff7326f23143fc2a289b3f780a923b321ca90000d554a73ba82")
    previous = json.loads(path.read_bytes())["rows"]
    inputs = list(development(archive, folder))
    rows = []
    for seed in (493, 494):
        bg = next(extra(seed))[1]
        for peak in (4000, 800):
            for identity, speech in inputs:
                n = ((3*FS+len(speech)+255)//256+2)*256
                target = np.zeros(n)
                target[3*FS:3*FS+len(speech)] = peak*speech
                active = np.flatnonzero(abs(target) >= 0.1*peak)
                mic = pcm(bg[:n]+target[:, None])
                base = output_pcm(spectral(mic.astype(float)))
                old = previous[len(rows)]
                if (seed, peak, identity, digest(mic.tobytes()), digest(base.tobytes())) != (
                        old["seed"], old["peak"], old["clip"], old["input"],
                        old["metrics"]["488"]["sha256"]):
                    raise ValueError("input or baseline drift")
                padded = np.pad(base, (0, delay-256))
                result = process(padded, np.zeros_like(padded), *([mic] if spatial else []))
                if result.shape != padded.shape or np.any(result[:delay]):
                    raise ValueError("delay or length")
                metrics = score(result[delay:], target, active[0], active[-1]+1)
                reasons = failures(old["metrics"]["488"], metrics)
                rows.append(dict(seed=seed, peak=peak, clip=identity, input=old["input"],
                                 metrics=metrics, failures=reasons))
    if len(rows) != len(previous) or len(rows) != 160:
        raise ValueError("coverage")
    changes = {}
    for label, key in (("500", "old"), ("506", "new")):
        changes[label] = dict(
            lost=sum(not a[key] and bool(b["failures"]) for a, b in zip(previous, rows)),
            lost_items=sum(len(set(b["failures"])-set(a[key])) for a, b in zip(previous, rows)))
    return dict(rows=rows, passed=sum(not x["failures"] for x in rows), changes=changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--training", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--union", action="store_true")
    mode.add_argument("--immediate", action="store_true")
    parser.add_argument("--fade", action="store_true")
    args = parser.parse_args()
    if args.fade and not args.union:
        parser.error("--fade requires --union")
    delay = 512 if args.fade else 256

    def processor(y, ref):
        return dual(y, ref, args.union, args.fade, args.immediate)

    data = (compare(args.training, args.folder, processor, delay) if args.training
            else evaluate(args.folder, processor, delay))
    if args.fade:
        data["fade"] = True
    if args.immediate:
        data["immediate"] = True
    if args.union:
        data["union"] = True
    args.result.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
