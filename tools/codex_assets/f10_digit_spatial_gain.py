"""Paired waveform experiment on frozen actionable folds. Development only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_digit_projection import clips, evidence, extractor, measure, setups, status, stream, waveform
from f10_digit_request_gate import summary


def binaries(path, pins):
    programs = [path, Path(str(path)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != pins:
        raise ValueError("binary identity")
    return programs


def evaluate(reference, parent, probe, coherence, archive, timer, candidate, dry_run, pins):
    prior = evidence("447.results", reference)["development"]["rows"]
    models = evidence("446.results", parent)["development"]["models"]
    frozen = evidence("445.results", "b2cca865854803afc57c7518ba98bb963a3b3ae538240668f436b68031beb06d")["development"]["rows"]
    streams = binaries(timer, ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7","a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"])
    arms = [binaries(probe, ["db73abeb7a4c56925bcc0d6aa4890aa615233ffc144e79b4e5179ec57ba1d201","62fec6a006deee972e885a728297ebc312b4020797bbe87d5028bdbef0e96381"]), binaries(candidate, pins)]
    feature = extractor(coherence)
    audio = clips(archive)
    if len(prior) != 160 or len(frozen) != 160 or len(audio) != 40:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(prior))
    setup = setups([])
    start = 140*160+37

    def test(item):
        row, trace = item
        digest, v = audio[row["index"]]
        if digest != trace["sha256"] or any(trace[k] != row[k] for k in ("index", "peak", "k", "fold")):
            raise ValueError("view identity")
        quiet, cal, bg, noise = setup[row["k"], 0][:4]
        pair = bg.copy()
        voice = v*row["peak"]
        end = start+len(voice)
        pair[start:end] += voice[:, None]
        j = np.arange(330)
        speech = ((j+2)*160 > start) & (j*160 < end)
        first = (end+159)//160
        early = slice(first, first+20)
        mask = (np.frombuffer(bytes.fromhex(trace["paired"]["wire"]), np.uint8) & 1) != 0
        x = feature.features(pair)
        raw, action = stream(streams, x, mask, models[row["fold"]][1])
        values = []
        for programs in arms:
            out = waveform(programs, quiet, cal, pair, action)
            if not np.array_equal(out[:, 160] > 0, mask):
                raise ValueError("mask drift")
            if programs == arms[1]:
                prefix = waveform(programs, quiet, cal, pair[:180*160], action[:180])
                if prefix[:179].tobytes() != out[:179].tobytes():
                    raise ValueError("prefix drift")
            metrics = measure(out, pair, noise, start, voice)
            values.append(dict(metrics=metrics, stats=status(raw, action, speech, early, metrics),
                               active=int(action[speech].sum()), timely=int(action[early].sum())))
        if values[0] != row["paired"]:
            raise ValueError("reference drift")
        return dict(index=row["index"], k=row["k"], peak=row["peak"], fold=row["fold"],
                    **values[0], paired=values[1])

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(test, zip(prior, frozen)))
    return dict(rows=rows, overall=summary(rows), weak=summary([r for r in rows if r["peak"] == 750]))


def main(pins):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("probe", "coherence", "archive", "timer", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args()), pins=pins), allow_nan=False))


if __name__ == "__main__":
    main(["271e97ea0ed814d61c6940a9aad4607c519abd6fb8b91fcd2ab6db4b3dff540d","f6665cb7f7254436416a58d35c0e2d7815c42a35627c2aaccea47c0f5ffc784c"])
