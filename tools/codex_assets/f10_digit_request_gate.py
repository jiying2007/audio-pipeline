"""One frozen causal request gate. Leave one training speaker out per fold."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_digit_release_sources import actions, clips, evaluate as replay, measure, status
from f10_offset_history import design, extractor, fit
from f10_release_waves import evidence, passed, setups, waveform


def identity(pair):
    return hashlib.sha256(pair.astype("<f4").tobytes()).digest()


def train(archive, feature):
    manifest = Path(__file__).resolve().parents[2]/"docs/research/frontend-evolution-v1/FE_F10_434_INPUTS.json"
    meta = json.loads(manifest.read_bytes())
    names = meta["speakers"][:4]
    speaker = [names.index(f["path"].split("_")[1]) for f in meta["files"]
               if f["path"].split("_")[1] in names]
    audio, setup = clips(archive), setups([])
    lookup, views = {}, []
    start = 140*160+37
    for i, (_, voice) in enumerate(audio):
        end = start+len(voice)
        j = np.arange(330)
        speech = ((j+2)*160 > start) & (j*160 < end)
        first = (end+159)//160
        early = (j >= first) & (j < first+20)
        for k in (5, 13):
            for peak in (750, 3000):
                pair = setup[k, 0][2].copy()
                pair[start:end] += (voice*peak)[:, None]
                lookup[identity(pair)] = speaker[i]
                views.append((speaker[i], design(feature.features(pair), 5), speech, early))
    if len(lookup) != 160 or any(list(lookup.values()).count(n) != 40 for n in range(4)):
        raise ValueError("partition")
    models = []
    for test in range(5):
        group = [r[1:] for r in views if r[0] != test]
        x, speech, early = map(np.array, zip(*group))
        _, w, cut = fit(x, speech, early)
        models.append(dict(lag=5, weights=w.tolist(), threshold=cut, train=len(group)))
    return lookup, models


def pair_check(feature, choose):
    def intervene(pair, requests, mask, active, y, programs, quiet, cal, noise, start,
                  voice, speech, early):
        fold, spec = choose(pair)
        def permit(data):
            return design(feature.features(data), spec["lag"]) @ spec["weights"] > spec["threshold"]
        allowed = permit(pair)
        if not np.array_equal(allowed[:159], permit(pair[:160*160])[:159]):
            raise ValueError("prefix")
        gated = [r & allowed for r in requests]
        raw = np.logical_or.reduce(gated)
        arm = actions(mask, *gated)
        if (arm & ~active).any():
            raise ValueError("new action")
        out = waveform(programs, quiet, cal, pair, arm)
        change = arm ^ active
        stable = ~(change | np.r_[False, change[:-1]])
        if not np.array_equal(mask, out[:, 160] > 0) or y[stable].tobytes() != out[stable].tobytes():
            raise ValueError("wave drift")
        metrics = measure(out, pair, noise, start, voice)
        return dict(fold=fold, stats=status(raw, arm, speech, early, metrics), metrics=metrics,
                    active=int(arm[speech].sum()), changed=int(change.sum()))
    return intervene


def summary(rows):
    old = np.array([r["stats"] for r in rows])
    new = np.array([r["paired"]["stats"] for r in rows])
    prev = np.array([passed(r["metrics"]) for r in rows])
    curr = np.array([passed(r["paired"]["metrics"]) for r in rows])
    return dict(before=old.sum(0).tolist(), after=new.sum(0).tolist(),
                lost=(old & ~new).sum(0).tolist(), gained=(new & ~old).sum(0).tolist(),
                losses=(prev & ~curr).sum(0).tolist(), gains=(curr & ~prev).sum(0).tolist(),
                hops=[sum(r["active"] for r in rows), sum(r["paired"]["active"] for r in rows)])


def evaluate(reference, parent, slow, fast, probe, coherence, support, archive, dry_run):
    prior = evidence("434.results", reference)["development"]
    args = ("ad2c9e90c6f2e5210086be32c2d2f1f2cb6bbb6b4984224fe80eb795966c42a7", parent, slow, fast, probe, coherence, support, archive, dry_run)
    if dry_run:
        return replay(*args)
    feature = extractor(coherence)
    lookup, models = train(archive, feature)
    def choose(pair):
        fold = lookup[identity(pair)]
        return fold, models[fold]
    result = replay(*args, intervention=pair_check(feature, choose))
    rows = result["rows"]
    if [{k: v for k, v in r.items() if k != "paired"} for r in rows] != prior["rows"]:
        raise ValueError("baseline drift")
    return dict(rows=rows, models=models, overall=summary(rows),
                folds=[summary([r for r in rows if r["paired"]["fold"] == i]) for i in range(4)])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
