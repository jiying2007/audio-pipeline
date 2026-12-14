"""FE-F10-177. Screen adjacent speech and matched motion before wider replay."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_motion_background import window
from f10_motion_timing import RATE, digest, evidence, render, setups, variants
from union_retest import drop, score


def evaluate(parent, candidate, dry_run):
    old = evidence("126.results", "e7ef76c4eb4a7ac28607d1d98ba0a0850fa437c2acdd989b7ec395df7ec940ea")
    ref = evidence("176.results", "aa8fe73eef31e35fd33ec232e18cfe492668c3db23b2ff50fb09b6327a6d748c")["development"]
    lock = evidence("163.results", "3359d009a3ab3c9902b2237f324e9ee50ffae2414fb765916197edd404629ed2")
    control = evidence("166.results", "e53e6181c2ea62b6df39e084f7a1ac9e52f6c1f45544fb0a7374e4d57d04a04c")["development"]["controls"]
    programs = [[p, Path(str(p)+"san")] for p in (parent, candidate)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs[0]] != [
            s.split()[0] for s in lock["binary_sha256"].splitlines()]:
        raise ValueError("parent identity")
    if dry_run:
        return dict(views=32)
    setup = setups([])
    quiet, cal, _, noise, _, voices = setup[13, 0]
    bg = noise[:2*RATE]

    def apply(pair):
        a, b = [render(exes, quiet, cal, pair)[0] for exes in programs]
        if not np.array_equal(a[:, 160], b[:, 160]):
            raise ValueError("mask")
        return [arm[:, :160].astype(float).ravel() for arm in (a, b)]

    pure = apply(bg)
    attenuation = [drop(bg[RATE:], y[RATE:]) for y in pure]
    if attenuation[0] != ref["attenuation"][0]:
        raise ValueError("drop drift")
    rows, lost = {}, []
    for voice in voices:
        for scale in (1, .5):
            v = scale*voice
            for mode, other in variants(v):
                i = 96+len(rows)
                pair = bg.copy()
                pair[RATE:] += np.column_stack((v, other))
                if digest(pair[RATE:].astype("<f8")) != old["development"]["adjacent"]["rows"][i]["sha256"]:
                    raise ValueError("input")
                audio = apply(pair)
                if any(a[:RATE-160].tobytes() != b[:RATE-160].tobytes() for a, b in zip(audio, pure)):
                    raise ValueError("prefix")
                base = score(pair[RATE:, 0], v)
                a, b = [score(y[RATE:], v)-base for y in audio]
                prior = ref["rows"][str(i)]
                if prior["mode"] != mode or prior["delta"][0] != a:
                    raise ValueError("score drift")
                rows[i] = [a, b]
                if a >= -.3 > b:
                    lost.append(i)
    quiet, cal, bg, noise, _, _ = setup[5, 0]
    frames = [render(exes, quiet, cal, bg)[0] for exes in programs]
    if not np.array_equal(frames[0][:, 160], frames[1][:, 160]):
        raise ValueError("control mask")
    windows = {}
    for h in (150, 157, 166):
        windows[h] = [window(x, noise, h+100)["db"] for x in frames]
        if windows[h][0] != control[f"5/{h}/0"][1]["db"]:
            raise ValueError("background drift")
    passes = np.array([attenuation, *windows.values()]) >= 3
    if len(rows) != 32:
        raise ValueError("coverage")
    met = not lost and not (passes[:, 0] & ~passes[:, 1]).any() and passes[1:, 1, 0].any()
    return dict(met=bool(met), rows=rows, lost=lost, attenuation=attenuation, windows=windows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
