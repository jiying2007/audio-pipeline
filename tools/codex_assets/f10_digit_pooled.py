"""Freeze a single development-only model before evaluating new audio."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_digit_actionable import design, fit
from f10_digit_spatial_gain import binaries, clips, evidence, extractor, setups, stream


def evaluate(reference, parent, coherence, archive, timer, dry_run):
    frozen = evidence("446.results", reference)["development"]["models"]
    rows = evidence("445.results", parent)["development"]["rows"]
    probes = binaries(timer, ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7","a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"])
    audio = clips(archive)
    feature = extractor(coherence)
    if dry_run:
        return dict(clips=len(audio), views=len(rows))
    setup = setups([])
    j = np.arange(330)
    start = 140*160+37
    inputs = []
    for row in rows:
        digest, voice = audio[row["index"]]
        if digest != row["sha256"]:
            raise ValueError("voice identity")
        pair = setup[row["k"], 0][2].copy()
        pair[start:start+len(voice)] += voice[:, None]*row["peak"]
        trace = row["paired"]
        mask = (np.frombuffer(bytes.fromhex(trace["wire"]), np.uint8) & 1) != 0
        speech = (j >= trace["onset"]) & (j < trace["first"])
        window = (j >= trace["first"]) & (j < trace["first"]+20)
        inputs.append((feature.features(pair), mask, speech, window))
    x, mask, speech, window = map(np.array, zip(*inputs))
    folds = np.array([row["fold"] for row in rows])
    if np.bincount(folds).tolist() != [40]*4:
        raise ValueError("coverage")
    features = design(x, 5)
    for i in range(5):
        keep = folds != i
        positives = (window & mask)[keep]
        _, w, threshold = fit(features[keep], speech[keep], positives)
        model = dict(weights=w.tolist(), threshold=threshold, positives=int(positives.sum()))
        if i < 4 and model != frozen[i][1]:
            raise ValueError("model mismatch")
    votes = np.array([stream(probes, a, b, model) for a, b in zip(x, mask)])
    if votes[:, 0][speech].any() or votes[:, 1][speech].any():
        raise ValueError("training ceiling")
    return dict(model=model, checked=int(mask.size), speech=int(speech.sum()),
                training_only=True, timely=((votes & window[:, None]).any(-1)).sum(0).tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("parent")
    for name in ("coherence", "archive", "timer"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
