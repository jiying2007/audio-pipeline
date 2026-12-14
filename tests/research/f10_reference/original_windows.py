"""FE-F10-82: evaluate the frozen online stream with the original training split."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from follow_motion import Follow, RATE, WINDOW, activity, calibrate, cases, digest, evidence
from channel_stress import fixtures, variants
from motion_corr import MID
from online import powers, score
from freeze import compare


def audit():
    gap = evidence("15.results", "d6472de9c0a7d750a94a26d51ce68e21b435ebcca48e3fbd4feb84661621fe4a")["gap"]
    groups = []
    for g in gap["groups"]:
        rows = [r for r in gap["rows"] if (r["channel"], r["frames"]) == (g["channel"], g["frames"])]
        if len({r["case"] for r in rows}) != 8:
            raise ValueError("coverage")
        values = [10*np.log10(r["total"]["pause"]/r["total"]["zero"]) for r in rows]
        passed = bool(max(values) <= .3 and min(values) <= -1)
        if passed != g["met"] or not np.allclose(values, [r["total"]["delta_db"] for r in rows],
                                                  atol=1e-10, rtol=0):
            raise ValueError("gap drift")
        groups.append(dict(g, best=min(values), worst=max(values)))
    fixed = evidence("61.results", "4441fbf7470aae6d471601afcab354cd7cee62b58bfad1c5b4d0a0d11b4a5b40")["development"]["rows"]
    original = [r for r in fixed if r["scene"] != "interference"]
    if len(groups) != 10 or len(original) != 20 or len(fixed) != 24:
        raise ValueError("coverage")
    return dict(gap=groups, joint=[dict(scene=r["scene"], backend=r["backend"], profile=r["profile"],
                                       met=compare(r["scene"], r["normal"], r["candidate"])) for r in original])


def process(exes, pair, flags, quiet, level, upper):
    frames = np.pad(pair, ((0, 160), (0, 0))).reshape(-1, 160, 2)
    data = bytearray(quiet.astype("=f4").tobytes()+np.array([level, upper], dtype="=f8").tobytes())
    state = Follow(quiet, background=level, high=upper)
    audio, votes = [], []
    for hop, flag in zip(frames, flags):
        data.append(int(flag))
        data.extend(hop.astype("=f4").tobytes())
        audio.append(state.process(hop, flag))
        votes.append(2 if state.extra else int(not state.band[MID].any()))
    raw = None
    for exe in exes:
        p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
        if p.stderr or (raw is not None and raw != p.stdout):
            raise ValueError("C build drift")
        raw = p.stdout
    out = np.frombuffer(raw, dtype="=f4").reshape(101, 161)
    error = float(abs(out[:, :160]-audio).max())
    if not np.isfinite(out).all() or error > .1 or not np.array_equal(out[:, 160], votes):
        raise ValueError("decision or output mismatch")
    return out[1:, :160].astype(float).ravel(), np.concatenate(audio[1:]), error


def run(exes):
    fixed = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    priors = {r["sha256"]: r for r in fixed["rows"] if r["start"] == 5}
    records = {c["case"]: (p, m) for c, p, m, _ in cases((5, 13))}
    rows, drops = [], []
    for k, start, motion, flags, quiet, original, filtered in fixtures():
        if start != 5:
            continue
        folder, raw = records[k]
        train = raw[4*RATE:5*RATE, 0].astype(float)
        active = activity(folder, 4)
        mid = calibrate(train, active)
        z = np.lib.stride_tricks.sliding_window_view(train, 320)[::160][active[1:-1]]
        high = float((abs(np.fft.rfft(z*WINDOW)[:, 68:150])**2).sum(1).mean())
        if not mid or not high or len(z) != 99:
            raise ValueError("training")
        control, _, _ = process(exes, motion, np.zeros_like(flags), quiet, mid, high)
        if not np.array_equal(control, motion[:, 0]):
            raise ValueError("inactive bypass")
        y, ref, err = process(exes, motion, flags, quiet, mid, high)
        d, e = [10*np.log10(powers(motion[:, 0])/powers(v)) for v in (y, ref)]
        if max(abs(d-e)) > .001 or not np.array_equal(d >= 3, e >= 3):
            raise ValueError("power drift")
        drops.append(dict(case=k, mid=mid, high=high, train=digest(train.astype("<i2")),
                          drop=d.tolist(), error=err, metric_error=float(max(abs(d-e)))))
        for voice in (original, filtered):
            for scale in (1, .5):
                target = scale*voice
                for _, second in variants(target):
                    mixed = motion+np.column_stack((target, second))
                    key = digest(mixed.astype("<f8"))
                    old = priors.pop(key)
                    out, ref, error = process(exes, mixed, flags, quiet, mid, high)
                    baseline = score(mixed[:, 0], target)
                    delta, expected = score(out, target)-baseline, score(ref, target)-baseline
                    if abs(delta-expected) > .001 or (delta >= -.3) != (expected >= -.3):
                        raise ValueError("score drift")
                    rows.append(dict(case=k, kind=old["kind"], mode=old["mode"], scale=scale, sha256=key,
                                     error=error, metric_error=abs(delta-expected), previous=old["delta"],
                                     delta=delta, met=bool(delta >= -.3)))
    if priors or len(rows) != 64 or len(drops) != 2:
        raise ValueError("input coverage")
    return dict(recomputed=audit(), rows=rows, drops=drops)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", nargs=3, type=Path)
    print(json.dumps(run(parser.parse_args().programs), allow_nan=False))
