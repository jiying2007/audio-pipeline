"""Trace frozen development actions separately from in-speech distortion."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_digit_spatial_gain import (binaries, clips, evidence, extractor, measure, setups,
                                    status, stream, waveform)
from onset_sweep import score


def indices(bits):
    return np.flatnonzero(bits).tolist()


def evaluate(reference, parent, coherence, archive, timer, candidate, dry_run):
    if reference != "19849c4ab4b75d33d34b0fd1fc6f0006eaea58a9b2225dee23aee38099ff1565" or parent != "5e8c7fec699a06656fb5470da375f557a8dbed1bc601519ab6f5a3666abfb172":
        raise ValueError("evidence identity")
    rows = evidence("449.results", reference)["development"]["rows"]
    models = evidence("446.results", parent)["development"]["models"]
    frozen = evidence("445.results", "b2cca865854803afc57c7518ba98bb963a3b3ae538240668f436b68031beb06d")["development"]["rows"]
    streams = binaries(timer, ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7",
                               "a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"])
    programs = binaries(candidate, ["1db8448de23a2073e488432d3f016c1bdfa2b4bb683bcbf8e469d527308d3156",
                                    "a3e6107a000d5db151b44d85fae19d497f5dd4ce48b786888d6d47fbe96d5676"])
    feature = extractor(coherence)
    audio = clips(archive)
    if len(rows) != 160 or len(frozen) != 160 or len(audio) != 40 or len(models) != 4:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=160)
    setup = setups([])
    start = 140*160+37
    j = np.arange(330)

    def trace(k, fold, pair, expected=None):
        quiet, cal = setup[k, 0][:2]
        off = waveform(programs, quiet, cal, pair, np.zeros(330, bool))
        mask = off[:, 160] > 0
        if expected is not None and not np.array_equal(mask, expected):
            raise ValueError("eligibility drift")
        raw, act = stream(streams, feature.features(pair), mask, models[fold][1])
        out = waveform(programs, quiet, cal, pair, act)
        if not np.array_equal(act, raw & mask) or not np.array_equal(mask, out[:, 160] > 0):
            raise ValueError("action drift")
        changed = np.any(off[:, :160] != out[:, :160], axis=1)
        if np.any(changed & (np.cumsum(act) == 0)):
            raise ValueError("output changed before first action")
        return raw, act, out, dict(request=indices(raw), eligible=indices(mask),
                                   action=indices(act), changed=indices(changed))

    def test(item):
        r, prior = item
        digest, v = audio[r["index"]]
        key = {k: r[k] for k in ("index", "k", "peak", "fold")}
        if digest != prior["sha256"] or any(prior[k] != val for k, val in key.items()):
            raise ValueError("view identity")
        bg, noise = setup[r["k"], 0][2:4]
        pair = bg.copy()
        voice = v*r["peak"]
        end = start+len(voice)
        pair[start:end] += voice[:, None]
        mask = (np.frombuffer(bytes.fromhex(prior["paired"]["wire"]), np.uint8) & 1) != 0
        raw, act, out, data = trace(r["k"], r["fold"], pair, mask)
        speech = ((j+2)*160 > start) & (j*160 < end)
        first = (end+159)//160
        early = slice(first, first+20)
        metrics = measure(out, pair, noise, start, voice)
        stats = status(raw, act, speech, early, metrics)
        if r["paired"] != dict(metrics=metrics, stats=stats, active=int(act[speech].sum()),
                               timely=int(act[early].sum())):
            raise ValueError("449 score drift")
        reason = ("false_release" if any(stats[:2]) else "no_request" if not stats[2]
                  else "no_action" if not stats[3] else "acoustic" if not stats[4] else "pass")
        samples = out[:, :160].astype(float).ravel()
        prefix = []
        for hop in range(start//160, first):
            stop = min((hop+1)*160, end)
            x = voice[:stop-start]
            value = None
            if np.any(x):
                with np.errstate(divide="ignore", invalid="ignore"):
                    delta = score(samples[start:stop], x)-score(pair[start:stop, 0], x)
                if np.isfinite(delta):
                    value = float(delta)
            prefix.append(value)
        if prefix[-1] != metrics["delta"]:
            raise ValueError("prefix mismatch")
        damage = next((140+i for i, x in enumerate(prefix) if x is not None and x < -.3), None)
        return dict(**key, **data, reason=reason, start_sample=start, end_sample=end,
                    first_post=first, first_below=damage, prefix_delta=prefix, metrics=metrics,
                    eligible_post=int(mask[early].sum()))

    with ThreadPoolExecutor(max_workers=4) as pool:
        result = list(pool.map(test, zip(rows, frozen)))
    quiet = [dict(k=k, fold=f, **trace(k, f, setup[k, 0][2])[-1])
             for k in (5, 13) for f in range(4)]
    summary = {}
    for peak in (750, 3000):
        part = [r for r in result if r["peak"] == peak]
        summary[peak] = dict(stage=Counter(r["reason"] for r in part),
                             no_eligible=sum(not r["eligible_post"] for r in part),
                             below=sum(r["first_below"] is not None for r in part),
                             final=sum(r["metrics"]["delta"] < -.3 for r in part))
    return dict(rows=result, background=quiet, summary=summary)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("coherence", "archive", "timer", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
