"""Screen a single supplemental lag with the long detector held fixed."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_offset_history import design, extractor, fit, pulse, rows
from f10_release_waves import evidence, setups, sources


def delayed(x, spec):
    z = design(x, spec["lag"]) @ np.asarray(spec["weights"])
    hits = pulse(z, spec["threshold"])
    out = np.zeros_like(hits)
    out[..., 1:] = hits[..., :-1]
    return out


def windows(start, lead, length):
    j = np.arange(330)
    end = start+length*160
    first = (end+159)//160
    speech = (((j+2)*160 > start) & (j*160 < end)) | ((j < 100) & bool(lead))
    early = (j >= first) & (j < first+20)
    if early.sum() != 20 or (speech & early).any():
        raise ValueError("window")
    return speech, early


def evaluate(reference, selection, path, dry_run):
    frozen = evidence("430.results", reference)["development"]
    long = evidence("427.results", selection)["development"]["selected"]
    feature = extractor(path)
    traces = [r for r in rows(374, "498b891930c22939a0d194aa9ae74490ed4b908303d4403fd8c3a5efafa15fd1") if not r["offset"]]
    inputs = rows(243, "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")
    base = {r["i"]: r["new"][2] for r in rows(416, "e4d228f47260d916a6936f279cd7208dbd563940069781cf518beaa75d9a6c80") if not r["off"]}
    base.update({r["i"]: r["after"][2] for r in frozen["rows"] if not r["off"]})
    pressure = rows(127, "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")
    if (len(traces) != 640 or sum(base.values()) != frozen["groups"][0]["after"][2]
            or len(pressure) != 512 or len(inputs) != 648):
        raise ValueError("coverage")
    if dry_run:
        return dict(original=640, half=512)
    setup, load = setups([]), sources()
    original, half, seen = [], [], set()
    for r in traces:
        i, start, lead = r["i"], r["start"], r["lead"]
        pair, digest = load(i)
        if digest != inputs[i]["sha256"] or digest in seen:
            raise ValueError("input")
        seen.add(digest)
        full = feature.features(pair)
        original.append((full, *windows(start, lead, 100), base[i]))
    for i, r in enumerate(pressure, 136):
        start, lead = inputs[i]["start"], r["lead"]
        pair, digest = load(i)
        if digest != inputs[i]["sha256"] or digest not in seen:
            raise ValueError("pressure input")
        end = start+8000
        cut = pair.copy()
        cut[end:] = setup[r["case"], lead][2][end:]
        short = feature.features(cut)
        prefix = end//160-1
        if not np.array_equal(short[:prefix], feature.features(pair)[:prefix]):
            raise ValueError("future dependency")
        half.append((short, *windows(start, lead, 50), False))
    x, speech, early, prior = map(np.array, zip(*(original+half)))
    held = delayed(x, long)
    prior |= (held & early).any(axis=1)
    if prior[640:].sum() != frozen["duration"]["50"][0] or (held & speech).any():
        raise ValueError("long detector drift")
    candidates = []
    for lag in (0, 2, 5, 10, 20, 40):
        scores, weights, threshold = fit(design(x, lag), speech, early)
        arm = dict(lag=lag, weights=weights.tolist(), threshold=threshold)
        hits = delayed(x, arm)
        if (not np.isfinite(scores).all() or
                not np.array_equal(hits[:, :139], delayed(x[:, :139], arm))):
            raise ValueError("prefix")
        gains = (hits & early).any(axis=1) & ~prior
        arm.update(half=int(gains[640:].sum()), original=int(gains[:640].sum()),
                   pulses=int(hits.sum()), errors=int((hits & speech).sum()),
                   digest=hashlib.sha256(hits.tobytes()).hexdigest())
        candidates.append(arm)
    eligible = [r for r in candidates if not r["errors"] and r["half"]]
    best = max(eligible, key=lambda r: (r["half"], r["original"], -r["pulses"]), default=None)
    return dict(candidates=candidates, selected=best)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("selection")
    parser.add_argument("path", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
