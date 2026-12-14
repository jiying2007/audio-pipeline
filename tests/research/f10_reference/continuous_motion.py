"""FE-F10-76: paired continuous local motion across a speech boundary."""
import argparse
from functools import partial
import json

import numpy as np

from follow_motion import Follow, RATE, WINDOW, activity, calibrate, cases, digest, evidence, fixtures
from channel_stress import variants
from online import powers, score


def play(model, pair, quiet, flags):
    state = model(quiet)
    frames = np.pad(pair, ((0, 160), (0, 0))).reshape(-1, 160, 2)
    if len(frames) != len(flags):
        raise ValueError("activity coverage")
    audio, extra = [], []
    for frame, flag in zip(frames, flags):
        audio.append(state.process(frame, flag))
        extra.append(bool(state.extra))
    y = np.concatenate(audio[1:])
    if not np.isfinite(y).all() or len(state.levels) != 101:
        raise ValueError("stream state")
    return y, np.array(extra)


def drop(motion, y):
    return (10*np.log10(powers(motion[:, 0])/powers(y))).tolist()


def run():
    old = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    controls = {r["sha256"]: r for r in old["rows"]}
    windows = {(k, t): z for k, t, *z in fixtures()}
    rows, drops = [], []
    for case, folder, raw, _ in cases((5, 13)):
        k = case["case"]
        x = raw[3*RATE:4*RATE, 0].astype(float)
        active = activity(folder, 3)
        frames = np.lib.stride_tricks.sliding_window_view(x, 320)[::160][active[1:-1]]
        high = float((abs(np.fft.rfft(frames*WINDOW)[:, 68:150])**2).sum(1).mean())
        level = calibrate(x, active)
        if dict(case=k, sha256=digest(x.astype("<i2")), frames=len(frames),
                background=level, high=high) not in old["calibration"]:
            raise ValueError("calibration drift")
        model = partial(Follow, background=level, high=high)
        first, second = windows[k, 4], windows[k, 5]
        # Hop 100 starts at 4.99 s, hop 101 at 5.00 s.
        flags = np.r_[first[1], second[1][1:]]
        motion = np.concatenate((first[0], second[0]))
        quiet = first[2]
        if (not np.array_equal(motion, raw[4*RATE:6*RATE]) or not flags.all()
                or not np.array_equal(quiet, second[2])):
            raise ValueError("boundary drift")
        baseline, base_mask = play(model, motion, quiet, flags)
        for start in (4, 5):
            noise, single, _, original, filtered = windows[k, start]
            a = (start-4)*RATE
            region = slice(a, a+RATE)
            ref, _ = play(model, noise, quiet, single)
            prior = next(r for r in old["drops"] if r["case"] == k and r["start"] == start)
            if not np.allclose(drop(noise, ref), prior["drop"], atol=1e-10, rtol=0):
                raise ValueError("motion control")
            drops.append(dict(case=k, start=start, previous=prior["drop"], drop=drop(noise, baseline[region]),
                              extra=int(base_mask[a//160+1:a//160+101].sum())))
            for voice in (original, filtered):
                for scale in (1, .5):
                    v = voice*scale
                    for _, other in variants(v):
                        mixed = motion.copy()
                        mixed[region] += np.column_stack((v, other))
                        code = digest(mixed[region].astype("<f8"))
                        control = controls.pop(code)
                        y, mask = play(model, mixed, quiet, flags)
                        if start == 5 and (not np.array_equal(baseline[:RATE-160], y[:RATE-160])
                                           or not np.array_equal(mask[:100], base_mask[:100])):
                            raise ValueError("future leakage")
                        delta = score(y[region], v)-score(mixed[region, 0], v)
                        result = {name: control[name] for name in ("case", "start", "kind", "mode", "scale")}
                        result.update(sha256=code, previous=control["delta"], delta=delta, met=bool(delta >= -.3),
                                      extra=np.flatnonzero(mask).tolist())
                        if start == 4:
                            result["after"] = drop(second[0], y[RATE:])
                        rows.append(result)
    if controls or len(rows) != 128 or len(drops) != 4:
        raise ValueError("coverage")
    return dict(rows=rows, drops=drops)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(run(), allow_nan=False))
