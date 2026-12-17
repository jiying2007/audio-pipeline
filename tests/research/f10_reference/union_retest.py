"""FE-F10-87: replay fixed native streams against archived single and adjacent windows."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from continuous_motion import RATE, cases, digest, drop, evidence, fixtures, score, variants


def play(programs, pair, quiet, mid, high):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    data = quiet.astype("=f4").tobytes()+np.array([mid, high], dtype="=f8").tobytes()
    data += b"".join(bytes([1])+hop.tobytes() for hop in hops)
    raw = []
    for exe in programs:
        p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
        if p.stderr:
            raise ValueError("runtime diagnostics")
        raw.append(p.stdout)
    if raw[1] != raw[2]:
        raise ValueError("build drift")
    a, b = [np.frombuffer(x, dtype="=f4").reshape(len(hops), 161) for x in raw[:2]]
    for x in (a, b):
        if not np.isfinite(x).all() or not np.isin(x[:, -1], [0, 1, 2]).all():
            raise ValueError("output")
    changed = a[:, -1] != b[:, -1]
    if not np.all((a[changed, -1] == 0) & (b[changed, -1] == 2)):
        raise ValueError("non-additive vote")
    return [x[1:, :160].astype(float).ravel() for x in (a, b)], np.flatnonzero(changed).tolist()


def check(x, y, threshold):
    if np.max(np.abs(np.asarray(x)-y)) > .001 or not np.array_equal(
            np.asarray(x) >= threshold, np.asarray(y) >= threshold):
        raise ValueError("archived score drift")


def run(programs, single):
    old = (evidence("82.results", "79480dda3ffc2e2b2f22970ebc919f61323b66907a7ce9a9becc5c32642872fb") if single else
           evidence("76.results", "89a17f36ab31ee0e734c5df9916a2346eafa4678b6c5cff56822a21c40538d02"))["development"]
    training = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    controls = {r["sha256"]: r for r in old["rows"]}
    windows = {(k, t): z for k, t, *z in fixtures()}
    rows, drops = [], []
    first = 5 if single else 4
    for case, _, raw, _ in cases((5, 13)):
        k = case["case"]
        calibration = next(r for r in (old["drops"] if single else training["calibration"]) if r["case"] == k)
        if digest(raw[(first-1)*RATE:first*RATE, 0].astype("<i2")) != calibration["train" if single else "sha256"]:
            raise ValueError("training drift")
        args = windows[k, first][2], calibration["mid" if single else "background"], calibration["high"]
        noise = raw[first*RATE:6*RATE].astype(float)
        pure, changes = play(programs, noise, *args)
        for t in range(first, 6):
            motion, flags, quiet, original, filtered = windows[k, t]
            a = (t-first)*RATE
            region = slice(a, a+RATE)
            if not flags.all() or not np.array_equal(quiet, args[0]) or not np.array_equal(motion, noise[region]):
                raise ValueError("window drift")
            prior = next(r for r in old["drops"] if r["case"] == k and (single or r["start"] == t))
            d = [drop(motion, y[region]) for y in pure]
            check(d[0], prior["drop"], 3)
            drops.append(dict(case=k, start=t, drop=d, added=changes))
            for voice in (original, filtered):
                for scale in (1, .5):
                    v = voice*scale
                    for _, other in variants(v):
                        mixed = noise.copy()
                        mixed[region] += np.column_stack((v, other))
                        key = digest(mixed[region].astype("<f8"))
                        ref = controls.pop(key)
                        audio, added = play(programs, mixed, *args)
                        base = score(mixed[region, 0], v)
                        delta = [score(y[region], v)-base for y in audio]
                        check(delta[0], ref["delta"], -.3)
                        row = dict(case=k, start=t, sha256=key, delta=delta, added=added)
                        if t == 4:
                            row["after"] = [drop(noise[RATE:], y[RATE:]) for y in audio]
                            check(row["after"][0], ref["after"], 3)
                        rows.append(row)
    if controls or len(rows) != (64 if single else 128):
        raise ValueError("coverage")
    return dict(rows=rows, drops=drops)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", type=Path, nargs=3)
    programs = parser.parse_args().programs
    print(json.dumps(dict(single=run(programs, True), adjacent=run(programs, False)), allow_nan=False))
