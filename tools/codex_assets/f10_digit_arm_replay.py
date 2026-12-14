"""Cortex-A7 emulation: check the projection stream and original-window DSP."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_digit_original import drop, fixtures, score
from f10_digit_spatial_gain import binaries, clips, evidence, extractor, setups
from f10_offset_history import design


def execute(cmd, data):
    p = subprocess.run(cmd, input=data, capture_output=True, timeout=30, check=True)
    if p.stderr:
        raise ValueError("unexpected diagnostics")
    return p.stdout


def audio(header, hops, flags, host, arm):
    data = header+b"".join(bytes([int(f)])+x.tobytes() for f, x in zip(flags, hops))
    raw = [execute([p], data) for p in host]
    if raw[0] != raw[1]:
        raise ValueError("sanitizer")
    target = execute(arm, data)
    a, b = [np.frombuffer(x, "=f4").reshape(101, 161) for x in (raw[0], target)]
    if not np.array_equal(a[:, 160], b[:, 160]) or not np.isfinite(b).all():
        raise ValueError("vote or numeric drift")
    return a, b, raw[0] == target


def evaluate(reference, parent, coherence, archive, timer, probe, detector, wave, qemu, dry_run):
    model = evidence("452.results", reference)["development"]["model"]
    traces = evidence("445.results", parent)["development"]["rows"]
    training = evidence("82.results", "79480dda3ffc2e2b2f22970ebc919f61323b66907a7ce9a9becc5c32642872fb")["development"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in (detector, wave, qemu)] != ["60ff27fc7784a783a136bee86e52d3f9a0f8471c6acfdd859dce36e6d47142b0","81087b97224627395d4e06c2a556ceaaafd84f92069b097c612ad070aa6768e2","c1abf0483df2df2f2110d725fc305c7a6478604c5df77b482f602ba97565cc27"]:
        raise ValueError("ARM identity")
    classifiers = binaries(timer, ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7","a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"])
    host = binaries(probe, ["18f6332c75fd213aa2c0246d4edb56c0cc564831d887e12cfed25d589d1b442d","923be39e7bfd0b626cbf97715cb03d9cc590bdc7326f41589555aa593e52f097"])
    feature = extractor(coherence)
    voices = clips(archive)
    if dry_run:
        return dict(clips=len(voices), traces=len(traces))
    arm = [qemu, "-cpu", "cortex-a7"]
    params = np.r_[model["weights"], model["threshold"]].astype("=f8").tobytes()

    def encode(x, mask):
        raw = design(x, 5) @ model["weights"] > model["threshold"]
        wire = b"".join(bytes([1+int(m)])+v.tobytes() for m, v in zip(mask, x.astype("=f8")))
        return bytes([0])+wire, (raw.astype(np.uint8)*(1+2*mask.astype(np.uint8))).tobytes()

    setup = setups([])
    data = bytearray(params)
    expected = bytearray()
    start = 140*160+37
    for row in traces:
        pair = setup[row["k"], 0][2].copy()
        digest, voice = voices[row["index"]]
        if digest != row["sha256"]:
            raise ValueError("input")
        pair[start:start+len(voice)] += (voice*row["peak"])[:, None]
        mask = (np.frombuffer(bytes.fromhex(row["paired"]["wire"]), np.uint8) & 1) != 0
        wire, codes = encode(feature.features(pair), mask)
        data.extend(wire)
        expected.extend(codes)
    if len(expected) != 52800 or 3 not in expected:
        raise ValueError("action coverage")
    for cmd in [[p] for p in classifiers]+[arm+[detector]]:
        if execute(cmd, bytes(data)) != expected:
            raise ValueError("projection mismatch")

    rows = []
    for k, second, noise, flags, quiet, original, _ in fixtures():
        if second != 5:
            continue
        cal = next(x for x in training["drops"] if x["case"] == k)
        header = quiet.astype("=f4").tobytes()+np.array([cal["mid"], cal["high"]], "=f8").tobytes()
        for scale in (0., 1., .5):
            voice = original*scale
            pair = noise+voice[:, None]
            hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(101, 320)
            _, off, same = audio(header, hops, np.zeros(101), host, arm+[wave])
            if not same or off[0].any() or off[:, 160].any() or not np.array_equal(off[1:, :160].ravel(), pair[:, 0]):
                raise ValueError("bypass")
            _, on, _ = audio(header, hops, flags, host, arm+[wave])
            wire, codes = encode(feature.features(pair), on[1:, 160] > 0)
            decisions = execute(arm+[detector], params+wire)
            if decisions != codes:
                raise ValueError("original codes")
            control = flags.astype(int)+np.r_[0, np.frombuffer(decisions, np.uint8) == 3]
            a, b, same = audio(header, hops, control, host, arm+[wave])
            def metrics(y):
                out = y[1:, :160].astype(float).ravel()
                return [score(out, voice)-score(pair[:, 0], voice)] if scale else list(drop(noise, out))
            rows.append(dict(k=k, scale=scale, host=metrics(a), arm=metrics(b), identical=same,
                             max_error=float(np.max(np.abs(a-b))), actions=decisions.count(3)))
    if len(rows) != 6:
        raise ValueError("coverage")
    return dict(checked=len(expected), actions=expected.count(3), bypass=6, rows=rows,
                met=all(min(r["arm"]) >= (-.3 if r["scale"] else 3.) for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("coherence", "archive", "timer", "probe", "detector", "wave", "qemu"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
