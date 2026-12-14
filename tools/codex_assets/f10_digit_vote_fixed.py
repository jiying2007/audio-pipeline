"""Evaluation only. Replay the frozen 453 cohort against the 476 probe."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path

import numpy as np

from f10_digit_fixed_test import (binaries, clips, evidence, extractor, measure,
                                  setups, status, stream, summary, waveform)


def evaluate(reference, parent, probe, coherence, archive, timer, candidate, dry_run):
    if (reference, parent) != ("c19e58d16093c71cdcc608104bb5eb41bffb5052a178deff7e0237b9cb7b3a74",
                                "19849c4ab4b75d33d34b0fd1fc6f0006eaea58a9b2225dee23aee38099ff1565"):
        raise ValueError("evidence identity")
    model = evidence("452.results", reference)["development"]["model"]
    prior = evidence("453.results", "f8ed8f9ea5fb69329db954ae03f7c2f25ce5253b56869a9659ff403ec8a975a7")["evaluation"]["rows"]
    pins = evidence("476.results", "7364846e65b2925754da05f2ea8125cca3cb1603bc74a08805afeed961e7ce40")["hashes"]
    streams = binaries(timer, ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7",
                               "a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"])
    arms = (binaries(probe, ["1db8448de23a2073e488432d3f016c1bdfa2b4bb683bcbf8e469d527308d3156","a3e6107a000d5db151b44d85fae19d497f5dd4ce48b786888d6d47fbe96d5676"]), binaries(candidate, pins))
    feature = extractor(coherence)
    audio = clips(archive)
    if len(prior) != 240 or len(audio) != 60:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(prior))
    setup = setups([])
    start = 140*160+37

    def trial(job):
        old, (i, k, peak) = job
        sha, clip, speaker = audio[i]
        key = dict(index=i, k=k, peak=peak, speaker=speaker, sha256=sha, samples=len(clip))
        if any(old[name] != value for name, value in key.items()):
            raise ValueError("identity")
        quiet, cal, bg, noise = setup[k, 0][:4]
        pair = bg.copy()
        voice = clip*peak
        end = start+len(voice)
        if end+8160 > len(pair):
            raise ValueError("length")
        pair[start:end] += voice[:, None]
        j = np.arange(330)
        speech = ((j+2)*160 > start) & (j*160 < end)
        first = (end+159)//160
        early = slice(first, first+20)
        mask = waveform(arms[0], quiet, cal, pair, np.zeros(330, bool))[:, 160] > 0
        raw, action = stream(streams, feature.features(pair), mask, model)
        results = []
        for programs in arms:
            out = waveform(programs, quiet, cal, pair, action)
            if not np.array_equal(out[:, 160] > 0, mask):
                raise ValueError("mask drift")
            m = measure(out, pair, noise, start, voice)
            results.append(dict(metrics=m, stats=status(raw, action, speech, early, m),
                                active=int(action[speech].sum())))
        if results[0] != old["paired"] or results[0]["stats"][:4] != results[1]["stats"][:4]:
            raise ValueError("control drift")
        return dict(**key, **results[0], paired=results[1])

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, zip(prior, product(range(60), (5, 13), (750, 3000)))))
    initial = [dict(old, paired=row["paired"]) for old, row in zip(prior, rows)]
    return dict(rows=rows, overall=summary(rows), versus425=summary(initial),
                weak=summary([r for r in rows if r["peak"] == 750]),
                other=summary([r for r in rows if r["speaker"] >= 4]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("probe", "coherence", "archive", "timer", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
