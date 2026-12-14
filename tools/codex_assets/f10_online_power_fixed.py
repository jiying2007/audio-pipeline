"""Fixed-input evaluation for the self-contained online C frontend."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_digit_fixed_test import clips, evidence, measure, setups, status
from f10_digit_request_gate import summary
from f10_digit_original import drop, fixtures, score


def evaluate(reference, parent, archive, qemu, folder, dry_run):
    if reference != "f09b470fe14c387d5e7e04663cc3778375db73b74d9b7633f00da71d042b91e7" or parent != "f8ed8f9ea5fb69329db954ae03f7c2f25ce5253b56869a9659ff403ec8a975a7":
        raise ValueError("evidence identity")
    pins = evidence("481.results", reference)["online"]
    prior = evidence("453.results", parent)["evaluation"]["rows"]
    training = evidence("82.results", "79480dda3ffc2e2b2f22970ebc919f61323b66907a7ce9a9becc5c32642872fb")["development"]
    files = [folder / k for k in ("host", "san", "arm")]+[qemu]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in files] != pins + ["c1abf0483df2df2f2110d725fc305c7a6478604c5df77b482f602ba97565cc27"]:
        raise ValueError("kit identity")
    commands = [[files[0]], [files[1]], [qemu, "-cpu", "cortex-a7", files[2]]]
    audio = clips(archive)
    if dry_run:
        return dict(views=len(prior), clips=len(audio))

    def run(pair, quiet, mid, high, flags):
        hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
        if len(hops) != len(flags):
            raise ValueError("length")
        data = quiet.astype("=f4").tobytes()+np.array([mid, high], "=f8").tobytes()
        data += b"".join(bytes([int(f)])+h.tobytes() for f, h in zip(flags, hops))
        raw = None
        for cmd in commands:
            p = subprocess.run(cmd, input=data, capture_output=True, check=True, timeout=30)
            if p.stderr or (raw is not None and raw != p.stdout):
                raise ValueError("binary drift")
            raw = p.stdout
        out = np.frombuffer(raw, "=f4").reshape(len(hops), 162)
        if not np.isfinite(out).all() or out[0, 161] or not np.isin(out[:, 161], (0, 1)).all():
            raise ValueError("numeric output")
        return out

    original = []
    for k, second, noise, active, quiet, original_voice, _ in fixtures():
        if second != 5:
            continue
        cal = next(x for x in training["drops"] if x["case"] == k)
        for scale in (0., 1., .5):
            v = original_voice*scale
            pair = noise+v[:, None]
            off = run(pair, quiet, cal["mid"], cal["high"], np.zeros(101))
            if off[0].any() or off[:, 160:].any() or not np.array_equal(off[1:, :160].ravel(), pair[:, 0]):
                raise ValueError("bypass")
            on = run(pair, quiet, cal["mid"], cal["high"], active)
            y = on[1:, :160].astype(float).ravel()
            values = [score(y, v)-score(pair[:, 0], v)] if scale else list(drop(noise, y))
            original.append(dict(k=k, scale=scale, values=values, requests=int(on[:, 161].sum())))

    setup = setups([])
    start = 140*160+37
    def test(record):
        quiet, cal, bg, noise = setup[record["k"], 0][:4]
        digest, v, speaker = audio[record["index"]]
        if len(v) != record["samples"] or digest != record["sha256"] or speaker != record["speaker"]:
            raise ValueError("identity")
        pair = bg.copy()
        voice = v*record["peak"]
        end = start+len(v)
        pair[start:end] += voice[:, None]
        y = run(pair, quiet, cal["background"], cal["high"], np.ones(331))[1:]
        raw = y[:, 161] > 0
        active = raw & (y[:, 160] > 0)
        j = np.arange(330)
        speech = ((j+2)*160 > start) & (j*160 < end)
        first = (end+159)//160
        metrics = measure(y, pair, noise, start, voice)
        results = dict(metrics=metrics, stats=status(raw, active, speech, slice(first, first+20), metrics),
                       active=int(active[speech].sum()))
        if (results["stats"][:4] != record["paired"]["stats"][:4] or
                results["active"] != record["paired"]["active"]):
            raise ValueError("control drift")
        return dict(index=record["index"], k=record["k"], peak=record["peak"],
                    speaker=speaker, **record["paired"], paired=results)

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(test, prior))
    if len(rows) != 240 or len(original) != 6:
        raise ValueError("coverage")
    initial = [dict(old, paired=row["paired"]) for old, row in zip(prior, rows)]
    return dict(original=original, bypass=6, rows=rows, overall=summary(rows),
                weak=summary([r for r in rows if r["peak"] == 750]),
                other=summary([r for r in rows if r["speaker"] >= 4]),
                versus425=summary(initial),
                met=all(min(r["values"]) >= (-.3 if r["scale"] else 3.) for r in original),
                joint=all(r["paired"]["stats"][-1] for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("archive", "qemu", "folder"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
