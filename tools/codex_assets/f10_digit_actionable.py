"""Leave one speaker out. Fit the same independent detector on actionable positives."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_digit_request_gate import identity, summary
from f10_digit_release_sources import clips, evaluate as replay, measure, status
from f10_offset_history import design, extractor, fit
from f10_release_waves import evidence, setups, waveform


def train(rows, archive, feature, reference):
    audio, setup = clips(archive), setups([])
    lookup, views = {}, []
    start, j = 140*160+37, np.arange(330)
    for r in rows:
        digest, voice = audio[r["index"]]
        if digest != r["sha256"]:
            raise ValueError("voice identity")
        pair = setup[r["k"], 0][2].copy()
        end = start+len(voice)
        pair[start:end] += (voice*r["peak"])[:, None]
        t = r["paired"]
        mask = (np.frombuffer(bytes.fromhex(t["wire"]), np.uint8) & 1) != 0
        speech = (j >= t["onset"]) & (j < t["first"])
        window = (j >= t["first"]) & (j < t["first"]+20)
        lookup[identity(pair)] = (r["fold"], mask)
        views.append((r["fold"], design(feature.features(pair), 5), speech, window, mask))
    if len(lookup) != 160:
        raise ValueError("view collision")
    models = []
    for fold in range(4):
        x, speech, window, mask = map(np.array, zip(*(v[1:] for v in views if v[0] != fold)))
        if len(x) != 120:
            raise ValueError("partition")
        arms = []
        for positive in (window, window & mask):
            _, w, cut = fit(x, speech, positive)
            arms.append(dict(weights=w.tolist(), threshold=cut, positives=int(positive.sum())))
        if any(arms[0][k] != reference[fold][k] for k in ("weights", "threshold")):
            raise ValueError("model drift")
        models.append(arms)
    return lookup, models


def evaluate(reference, parent, slow, fast, probe, coherence, support, archive, dry_run):
    rows = evidence("445.results", reference)["development"]["rows"]
    old = evidence("435.results", "dd0b9206a042eb5dc2f865b45863801e5caac4f5a1efac3aab833af5eafa62be")["development"]
    args = ("ad2c9e90c6f2e5210086be32c2d2f1f2cb6bbb6b4984224fe80eb795966c42a7", parent, slow, fast, probe,
            coherence, support, archive, dry_run)
    if dry_run:
        return replay(*args)
    feature = extractor(coherence)
    lookup, models = train(rows, archive, feature, old["models"])

    def compare(pair, requests, mask, active, y, programs, quiet, cal, noise, start, v, speech, early):
        fold, expected = lookup[identity(pair)]
        if not np.array_equal(mask, expected):
            raise ValueError("mask")
        x = design(feature.features(pair), 5)
        prefix = design(feature.features(pair[:180*160]), 5)
        if not np.array_equal(prefix[:179], x[:179]):
            raise ValueError("prefix")
        arms = []
        for model in models[fold]:
            raw = x @ model["weights"] > model["threshold"]
            action = raw & mask
            out = waveform(programs, quiet, cal, pair, action)
            changed = action ^ active
            fixed = ~(changed | np.r_[False, changed[:-1]])
            if not np.array_equal(y[:, 160], out[:, 160]) or y[fixed].tobytes() != out[fixed].tobytes():
                raise ValueError("wave drift")
            metrics = measure(out, pair, noise, start, v)
            arms.append(dict(metrics=metrics, stats=status(raw, action, speech, early, metrics),
                             active=int(action[speech].sum()), timely=int(action[early].sum())))
        return arms

    pairs = replay(*args, intervention=compare)["rows"]
    if len(pairs) != 160:
        raise ValueError("coverage")
    result = []
    for row, ref in zip(pairs, rows):
        if any(row[k] != ref[k] for k in row if k != "paired"):
            raise ValueError("baseline drift")
        control, test = row["paired"]
        result.append(dict(index=row["index"], k=row["k"], peak=row["peak"], fold=ref["fold"],
                           **control, paired=test))
    return dict(rows=result, models=models, overall=summary(result),
                weak=summary([r for r in result if r["peak"] == 750]),
                folds=[summary([r for r in result if r["fold"] == i]) for i in range(4)])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
