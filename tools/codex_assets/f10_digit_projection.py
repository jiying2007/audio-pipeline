"""Compare both frozen classifiers against the streaming projection and replay."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_digit_actionable import identity, clips, setups, design, evidence, extractor, measure, replay, status, waveform


def stream(programs, x, mask, model):
    head = np.r_[model["weights"], model["threshold"]].astype("=f8").tobytes()
    body = b"".join(bytes([1+int(m)])+r.tobytes() for r, m in zip(x.astype("=f8"), mask))
    raw = design(x, 5) @ model["weights"] > model["threshold"]
    expected = (raw.astype(np.uint8)*(1+2*mask.astype(np.uint8))).tobytes()
    data = head + body + bytes([0]) + body[:180*129]
    for exe in programs:
        p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
        if p.stderr or p.stdout != expected+expected[:180]:
            raise ValueError("projection mismatch")
    codes = np.frombuffer(p.stdout, np.uint8)[:len(x)]
    return codes > 0, codes == 3


def evaluate(reference, parent, slow, fast, probe, coherence, support, archive, candidate, dry_run):
    prior = evidence("446.results", reference)["development"]
    frozen = evidence("445.results", "b2cca865854803afc57c7518ba98bb963a3b3ae538240668f436b68031beb06d")["development"]["rows"]
    programs = [candidate, Path(str(candidate)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7","a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"]:
        raise ValueError("program identity")
    args = ("ad2c9e90c6f2e5210086be32c2d2f1f2cb6bbb6b4984224fe80eb795966c42a7", parent, slow, fast, probe, coherence,
            support, archive, dry_run)
    for exe in programs:
        for payload, code in [(b"", 2), (bytes(264)+b"\x03", 3), (bytes(264)+b"\x01", 3),
                              (bytes(264)+b"\x02"+np.full(16, np.nan).tobytes(), 4)]:
            p = subprocess.run([exe], input=payload, capture_output=True, timeout=30)
            if p.returncode != code or p.stdout or p.stderr:
                raise ValueError("invalid input accepted")
    if dry_run:
        return replay(*args)
    feature = extractor(coherence)
    audio, setup = clips(archive), setups([])
    folds = {}
    for row in frozen:
        digest, voice = audio[row["index"]]
        if digest != row["sha256"]:
            raise ValueError("voice identity")
        pair = setup[row["k"], 0][2].copy()
        start = 140*160+37
        pair[start:start+len(voice)] += voice[:, None]*row["peak"]
        folds[identity(pair)] = (row["fold"], row["paired"]["wire"])
    if len(folds) != 160:
        raise ValueError("ambiguous trace identity")

    def test(pair, requests, mask, active, y, probes, quiet, cal, noise, start, v, speech, early):
        wire = sum(x.astype(np.uint8) << i for i, x in enumerate((mask, *requests))).tobytes()
        fold, expected = folds[identity(pair)]
        if expected != wire.hex():
            raise ValueError("control trace")
        x = feature.features(pair)
        arms = []
        for model in prior["models"][fold]:
            raw, action = stream(programs, x, mask, model)
            out = waveform(probes, quiet, cal, pair, action)
            if not np.array_equal(y[:, 160], out[:, 160]):
                raise ValueError("mask")
            metrics = measure(out, pair, noise, start, v)
            arms.append(dict(metrics=metrics, stats=status(raw, action, speech, early, metrics),
                             active=int(action[speech].sum()), timely=int(action[early].sum())))
        return dict(fold=fold, arms=arms)

    rows = replay(*args, intervention=test)["rows"]
    if len(rows) != len(prior["rows"]) or len(rows) != 160:
        raise ValueError("coverage")
    for row, old in zip(rows, prior["rows"]):
        left, right = row["paired"]["arms"]
        if dict(index=row["index"], k=row["k"], peak=row["peak"], fold=row["paired"]["fold"],
                **left, paired=right) != old:
            raise ValueError("score mismatch")
    return dict(rows=prior["rows"], overall=prior["overall"], checked=2*len(rows)*330)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
