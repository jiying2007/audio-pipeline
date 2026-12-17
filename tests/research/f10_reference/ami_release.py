"""FE-F10-91: evaluation-only AMI views. No audio or transcripts in results."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from paired_training import RATE, activity, cases, digest, evidence, fixtures, packed, play, score
from prior_motion import windows
from continuous_motion import drop


def single(programs, quiet, cal, pair):
    data = quiet.astype("=f4").tobytes()
    data += np.array([cal["background"], cal["high"]], dtype="=f8").tobytes()
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(101, 320)
    data += b"".join(bytes([1])+hop.tobytes() for hop in hops)
    outputs = []
    for exe in programs:
        p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
        if p.stderr:
            raise ValueError("diagnostic")
        outputs.append(p.stdout)
    if outputs[-1] != outputs[-2]:
        raise ValueError("build drift")
    for buf in outputs[:-1]:
        frames = np.frombuffer(buf, dtype="=f4").reshape(101, 161)
        if not np.isfinite(frames).all() or not np.isin(frames[:, 160], [0, 1, 2]).all():
            raise ValueError("output")
        yield frames[1:, :160].astype(float).ravel()


def evaluate(ami, arrays, programs):
    lock = evidence("45_INPUTS", "a7c18f71234f9f871f99cd49f2db816d572f693234ea6243ef3228a2babe9fbf")
    source = evidence("46.results", "25a2fe4708255dc68145891b124e4e33e967e7560f633691f22590db6a75eeb9")["evaluation"]["rows"]
    old = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")
    pure = evidence("83.results", "7efde3f44abb146f22c933a0b9d98fd62e37c26a2a8101581c167a690311f6b3")["development"]["pure"]
    clips = {info["sha256"]: v[:RATE] for info, v in windows(ami, arrays, lock["audio"]) if v is not None}
    records = {k: (motion, flags, quiet) for k, t, motion, flags, quiet, *_ in fixtures() if t == 5}
    raw = {c["case"]: (folder, m) for c, folder, m, _ in cases((5, 13))}
    rows = []
    for r, ref in zip(source, old["evaluation"]["rows"]):
        k = r["case"]
        folder, m = raw[k]
        motion, flags, quiet = records[k]
        cal = next(x for x in old["development"]["calibration"] if x["case"] == k)
        noise = m[5*RATE:8*RATE].astype(float)
        if (digest(m[3*RATE:4*RATE, 0].astype("<i2")) != cal["sha256"] or not flags.all()
                or not all(activity(folder, t).all() for t in (5, 6, 7))
                or not np.array_equal(noise[:RATE], motion)):
            raise ValueError("fixture drift")
        background = next(x for x in pure if x["case"] == k and x["train"] == 3)
        if digest(np.frombuffer(packed(noise), dtype=np.uint8)) != background["sha256"]:
            raise ValueError("motion drift")
        clip = clips[r["clip"]]
        v = np.rint(r["peak"]*clip/np.max(abs(clip)))
        voice = v if r["mode"] == "paired" else v[:, [0, 0]]
        mixed = motion+voice
        key = digest(mixed.astype("<i2"))
        if (key != r["sha256"] or key != ref["sha256"] or ref["mode"] != r["mode"]
                or abs(mixed).max() > 32767 or abs(score(mixed[:, 0], v[:, 0])-r["baseline"]) > 1e-8):
            raise ValueError("single drift")
        scores = [score(y, v[:, 0])-r["baseline"] for y in single(programs, quiet, cal, mixed)]
        if abs(scores[0]-ref["delta"]) > .001 or (scores[0] >= -.3) != ref["met"]:
            raise ValueError("control drift")
        pair = noise.copy()
        pair[RATE:2*RATE] += voice
        payload = packed(pair)
        base = score(pair[RATE:2*RATE, 0], v[:, 0])
        stream = []
        for exes in (programs[1:2], programs[2:]):
            y, _ = play(exes, quiet, cal["background"], cal["high"], payload)
            stream.append(dict(delta=score(y[1], v[:, 0])-base, after=drop(noise[2*RATE:], y[2])))
        rows.append(dict(case=k, mode=r["mode"], sha256=key, single=scores,
                         input=digest(np.frombuffer(payload, dtype=np.uint8)), stream=stream))
    if (len({r["sha256"] for r in rows}) != 64 or len(rows) != 64
            or len({r["clip"] for r in source}) != 8 or sum(r["mode"] == "paired" for r in rows) != 32):
        raise ValueError("coverage")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ami", type=Path)
    parser.add_argument("arrays", type=Path)
    parser.add_argument("programs", nargs=4, type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.ami, args.arrays, args.programs), allow_nan=False))
