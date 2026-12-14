"""Run all four frozen development models on the original motion windows."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_digit_spatial_gain import binaries, evidence, extractor, stream
from continuous_motion import digest, drop, fixtures, score


def process(programs, header, hops, flags):
    payload = header+b"".join(bytes([int(f)])+x.tobytes() for f, x in zip(flags, hops))
    raw = None
    for exe in programs:
        p = subprocess.run([exe], input=payload, check=True, capture_output=True, timeout=30)
        if p.stderr or (raw is not None and raw != p.stdout):
            raise ValueError("binary drift")
        raw = p.stdout
    y = np.frombuffer(raw, dtype="=f4").reshape(101, 161)
    if not np.isfinite(y).all() or not np.isin(y[:, 160], [0, 1, 2]).all():
        raise ValueError("output")
    return y


def evaluate(reference, parent, probe, coherence, timer, candidate, dry_run):
    evidence("449.results", reference)
    models = evidence("446.results", parent)["development"]["models"]
    original = evidence("100.results", "8a8c986721921793dac23e4e5a0bd6ac59bf733cf3ca078fcca929b5be4e7be2")["motion"]["rows"]
    training = evidence("82.results", "79480dda3ffc2e2b2f22970ebc919f61323b66907a7ce9a9becc5c32642872fb")["development"]
    streams = binaries(timer, ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7","a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"])
    base = binaries(probe, ["1db8448de23a2073e488432d3f016c1bdfa2b4bb683bcbf8e469d527308d3156","a3e6107a000d5db151b44d85fae19d497f5dd4ce48b786888d6d47fbe96d5676"])
    arm = binaries(candidate, ["18f6332c75fd213aa2c0246d4edb56c0cc564831d887e12cfed25d589d1b442d","923be39e7bfd0b626cbf97715cb03d9cc590bdc7326f41589555aa593e52f097"])
    feature = extractor(coherence)
    if dry_run:
        return dict(folds=len(models), cases=len(original))
    rows = []
    for k, start, noise, active, quiet, voice, _ in fixtures():
        if start != 5:
            continue
        cal = next(x for x in training["drops"] if x["case"] == k)
        header = quiet.astype("=f4").tobytes()+np.array([cal["mid"], cal["high"]], dtype="=f8").tobytes()
        for scale in (0., 1., .5):
            x = voice*scale
            pair = noise+x[:, None]
            key = digest(pair.astype("<f8"))
            if scale:
                prior = next(row for row in original if row["case"] == k)
                if key != next(s["sha256"] for s in prior["speech"] if s["scale"] == scale):
                    raise ValueError("input drift")
            hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(101, 320)
            off = process(arm, header, hops, np.zeros(101))
            if off[0].any() or off[:, 160].any() or not np.array_equal(off[1:, :160].ravel(), pair[:, 0]):
                raise ValueError("bypass")
            y = process(arm, header, hops, active)
            features = feature.features(pair)
            for fold, specs in enumerate(models):
                raw, action = stream(streams, features, y[1:, 160] > 0, specs[1])
                flags = active.astype(int)+np.r_[0, action.astype(int)]
                out = process(arm, header, hops, flags)
                full = np.r_[1, 1+action.astype(int)]
                original_out = process(base, header, hops, full)
                if not np.array_equal(original_out, process(arm, header, hops, full)):
                    raise ValueError("transport drift")
                if not np.array_equal(out[:, 160], y[:, 160]):
                    raise ValueError("mask drift")
                audio = out[1:, :160].astype(float).ravel()
                values = [score(audio, x)-score(pair[:, 0], x)] if scale else list(drop(noise, audio))
                if not np.isfinite(values).all():
                    raise ValueError("scores")
                rows.append(dict(k=k, scale=scale, sha256=key, fold=fold,
                                 active=int(active.sum()), requests=int(raw.sum()), actions=int(action.sum()),
                                 values=values, met=bool(min(values) >= (-.3 if scale else 3.))))
    if len(rows) != 24:
        raise ValueError("coverage")
    return dict(rows=rows, met=all(r["met"] for r in rows), bypass=6)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("probe", "coherence", "timer", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
