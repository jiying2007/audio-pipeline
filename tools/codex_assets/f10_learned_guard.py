"""FE-F10-512. A synthetic-only detector added to the fixed FE-510 gate."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

from .f10_common_replay import FS, digest
from .f10_dual_window import compare, dual
from .f10_joined import evaluate
from .f10_onset_eval import verify

LOCK = "62d5cc6b9e2b19d66b5beeb8057022db1b749a21529d34356296430ffc2c4203"
SHAPES = dict(mean=(26,), scale=(26,), w=(26, 12), b=(12,), v=(12,), c=(), threshold=())


def descriptors(power, base):
    if power.shape != base.shape or power.shape[-1] != 257:
        raise ValueError("spectrum")
    shape = power.shape[:-1]+(12, 10)
    p = power[..., 4:124].reshape(shape)
    b = base[..., 4:124].reshape(shape)
    floor = np.maximum(1., base.sum(axis=-1, keepdims=True)*1e-5)
    ratio = p.sum(-1)/(b.sum(-1)+floor)
    peak = (p/(b+floor[..., None])).max(-1)
    wide = np.stack((power.sum(-1)/(base.sum(-1)+1.),
                     power[..., 40:124].sum(-1)/(base[..., 40:124].sum(-1)+1.)), axis=-1)
    return np.log1p(np.concatenate((ratio, peak, wide), axis=-1))


def synth(rng, onset=False):
    n = 256*160
    t = np.arange(n)/FS
    drift = rng.uniform(0, 12)
    phase = 2*np.pi*(rng.uniform(60, 180)*t+drift*t*t/2)
    motor = sum(rng.uniform(80, 360)*np.sin(k*phase+rng.uniform(0, 6.28))
                for k in (1, 2, 4, 7))
    pole = rng.uniform(0.75, 0.97)
    noise = np.convolve(rng.normal(0, rng.uniform(85, 195), n), pole**np.arange(200))[:n]
    start = rng.uniform(0.8, 1.5)
    u = t-start
    env = np.clip(np.minimum(u/rng.uniform(0.01, 0.08), (rng.uniform(0.3, 0.8)-u)/0.06), 0, 1)
    pitch = rng.uniform(105, 310)+rng.uniform(2, 35)*np.sin(13*t)
    phi = 2*np.pi*np.cumsum(pitch)/FS
    voice = sum(np.sin(k*phi+rng.uniform(0, 6.28))/k for k in range(1, 14))
    voice += rng.uniform(0.03, 0.25)*rng.normal(size=n)
    clean = env*voice*np.exp(rng.uniform(np.log(160), np.log(2500)))
    windows = np.lib.stride_tricks.sliding_window_view(motor+noise+clean, 512)[::256]
    power = abs(np.fft.rfft(windows*np.hanning(512)))**2
    sums = np.vstack((np.zeros(257), power.cumsum(axis=0)))
    base = (sums[32:-1]-sums[:-33])/32
    activity = np.lib.stride_tricks.sliding_window_view(env, 512)[::256][32:].max(axis=1)
    positive = activity > 0.25
    if onset:
        positive &= positive.cumsum() <= 5
    keep = (activity == 0) | positive
    return descriptors(power[32:], base)[keep], (activity[keep] > 0).astype(float)


def train(onset=False):
    rng = np.random.default_rng(512)
    frames, labels = zip(*(synth(rng, onset) for _ in range(96)))
    x, y = np.vstack(frames), np.concatenate(labels)
    mean, scale = x.mean(0), x.std(0)
    x = (x-mean)/scale
    w, b = rng.normal(0, 0.18, (26, 12)), np.zeros(12)
    v, c = rng.normal(0, 0.18, 12), np.zeros(())
    params = [w, b, v, c]
    first, second = ([np.zeros_like(p) for p in params] for _ in range(2))
    for step in range(1, 121):
        h = np.tanh(np.einsum("ij,jk->ik", x, w)+b)
        logits = np.einsum("ij,j->i", h, v)+c
        delta = (1/(1+np.exp(-logits))-y)/len(y)
        hidden = delta[:, None]*v*(1-h*h)
        grads = (np.einsum("ij,ik->jk", x, hidden), hidden.sum(0),
                 np.einsum("ij,i->j", h, delta), delta.sum())
        for p, g, m, s in zip(params, grads, first, second):
            m[...] = 0.9*m+0.1*g
            s[...] = 0.999*s+0.001*g*g
            p -= 0.02*(m/(1-0.9**step))/(np.sqrt(s/(1-0.999**step))+1e-8)
    h = np.tanh(np.einsum("ij,jk->ik", x, w)+b)
    scores = np.einsum("ij,j->i", h, v)+c
    threshold = max(0., float(np.percentile(scores[y == 0], 99.9)))
    model = {k: np.asarray(a).tolist() for k, a in zip(SHAPES, (mean, scale, w, b, v, c, threshold))}
    return dict(model=model, frames=len(y), positive=int(y.sum()),
                hits=int(np.sum(scores[y == 1] > threshold)),
                false_triggers=int(np.sum(scores[y == 0] > threshold)))


def detector(model, *, decision=None):
    if set(model) != set(SHAPES):
        raise ValueError("model keys")
    arrays = {k: np.asarray(model[k], dtype=float) for k in SHAPES}
    for k, v in arrays.items():
        if v.shape != SHAPES[k] or not np.isfinite(v).all():
            raise ValueError("model value")
    if np.any(arrays["scale"] <= 0):
        raise ValueError("scale")
    mean, scale, w, b, v, c, threshold = arrays.values()

    def predict(power, base):
        x = (descriptors(power, base)-mean)/scale
        score = np.tanh(x@w+b)@v+c
        return bool(score > threshold) if decision is None else decision(score, threshold)
    return predict


def against_510(data, folder):
    against(data, folder, "510", LOCK)


def against(data, folder, label, expected):
    path = folder/f"FE_F10_{label}.results.json"
    verify(path, expected)
    old = json.loads(path.read_bytes())["rows"]
    if len(old) != len(data["rows"]):
        raise ValueError("coverage")
    losses = Counter()
    for prev, new in zip(old, data["rows"]):
        if any(prev[k] != new[k] for k in ("input", "clip", "peak", "seed")):
            raise ValueError("pair identity")
        losses["lost"] += int(not prev["failures"] and bool(new["failures"]))
        losses["lost_items"] += len(set(new["failures"])-set(prev["failures"]))
    data["changes"][label] = dict(losses)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--training", type=Path, help="FSDD development replay only")
    parser.add_argument("--fit", action="store_true", help="synthetic training only")
    parser.add_argument("--model", type=Path)
    parser.add_argument("--onset", action="store_true")
    args = parser.parse_args()
    if args.fit:
        if args.training or args.model:
            parser.error("fit accepts no external source")
        result = train(args.onset)
        if args.onset:
            result["onset"] = True
    else:
        if args.onset:
            parser.error("--onset is a training option")
        if not args.model:
            parser.error("--model required")
        blob = args.model.read_bytes()
        trigger = detector(json.loads(blob)["model"])

        def process(y, ref):
            return dual(y, ref, immediate=True, trigger=trigger)

        if args.training:
            result = compare(args.training, args.folder, process, 256)
            against_510(result, args.folder)
        else:
            result = evaluate(args.folder, process, 256)
        result["model_sha256"] = digest(blob)
    args.result.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
