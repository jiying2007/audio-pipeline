"""FE-533. High-frequency spatial weighting on the FE-528 mix."""
import argparse
import json
from pathlib import Path

import numpy as np

from .f10_background_attribution import locked, SMOOTH
from .f10_causal_fit import output_pcm
from .f10_dual_window import compare
from .f10_joined import evaluate
from .f10_learned_guard import against, against_510
from .f10_temporal_guard import BASE, FADE, MODEL, brief


def weights(pair):
    # The input to brief() already has a one-hop front-end delay.
    # Its last hop is buffered, so the last two raw hops are unused.
    channels = pair[:-512].astype(float).reshape(-1, 256, 2)
    a, b = np.diff(channels, axis=1).transpose(2, 0, 1)
    side = ((a-b)**2).sum(axis=1)
    mid = ((a+b)**2).sum(axis=1)
    return np.r_[0., np.minimum(1., side/(mid+1.))][:max(0, len(pair)//256-1)]


def smooth(x):
    pad = np.pad(x, ((0, 0), (1, 1)), mode="edge")
    return (pad[:, :-2]+2*x+pad[:, 2:])/4.


def periodic(result, pair, predict=False, guarded=False):
    # Output hop j+2 is aligned with raw pair hop j. Only use j-32 ... j-1.
    if len(pair) <= 34*256:
        return result
    mid = pair[:-3*256].mean(axis=1).reshape(-1, 256)
    spectrum = np.fft.rfft(mid, axis=1)
    a, b = spectrum[:-1], spectrum[1:]

    def rolling(x):
        sums = np.vstack((np.zeros((1, 129)), np.cumsum(x, axis=0)))
        return sums[31:]-sums[:-31]

    cross = rolling(a.conj()*b)
    corr = abs(cross)**2
    energy = rolling(abs(a)**2)*rolling(abs(b)**2)
    attenuation = 0.5*np.minimum(1., corr/(energy+1.))
    attenuation[:, [0, -1]] = 0.
    out = result.copy()
    blocks = out[34*256:].reshape(-1, 256)
    fft = np.fft.rfft(blocks, axis=1)
    if predict or guarded:
        phase = cross/np.maximum(abs(cross), 1e-12)
        past = np.fft.rfft(result[512:-256].reshape(-1, 256), axis=1)
        estimate = np.zeros_like(fft)
        for start in range(32):
            estimate = (estimate+past[start:start+len(fft)])*phase
        candidate = fft-attenuation*(estimate/32.)
        fft = np.where(abs(candidate) < abs(fft), candidate, fft) if guarded else candidate
    else:
        fft *= 1.-attenuation
    blocks[:] = output_pcm(np.fft.irfft(fft, axis=1))
    return out


def process(y, ref, pair, model, bypass=False, tonal=False, predict=False, guarded=False):
    if pair.shape != (len(y), 2) or len(y) % 256:
        raise ValueError("unaligned pair")
    periodic_mode = tonal or predict or guarded

    def mix(wet, dry):
        delta = smooth((dry.astype(float)-wet).reshape(-1, 256))
        if not bypass and not periodic_mode:
            delta += weights(pair)[:, None]*(smooth(delta)-delta)
        return output_pcm(wet+delta.ravel()/3.)
    result = brief(y, ref, model, blend=True, fade=True, mixer=mix)
    return periodic(result, pair, predict, guarded) if periodic_mode else result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--training", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--bypass", action="store_true")
    modes.add_argument("--tonal", action="store_true")
    modes.add_argument("--predict", action="store_true")
    modes.add_argument("--guarded", action="store_true")
    args = parser.parse_args()
    model = locked(args.folder, "512model", MODEL)["model"]

    def run(y, ref, pair):
        return process(y, ref, pair, model, args.bypass, args.tonal, args.predict, args.guarded)

    if args.training:
        data = compare(args.training, args.folder, run, 256, spatial=True)
        against_510(data, args.folder)
        against(data, args.folder, "512", BASE)
        against(data, args.folder, "522", FADE)
        against(data, args.folder, "520",
                "389eea39cf9670ca78688a844e3bcb706d1d51a68a64ba44af7d6d8d518b487d")
        if not args.bypass:
            against(data, args.folder, "528", SMOOTH)
    else:
        data = evaluate(args.folder, run, 256, spatial=True)
    experiment = 528 if args.bypass else 534 if args.tonal else 535 if args.predict else 533
    data.update(model_sha256=MODEL, experiment=536 if args.guarded else experiment)
    args.result.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
