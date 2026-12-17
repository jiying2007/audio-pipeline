"""FE-F10-73: inspect local active mid-band power without fitting thresholds."""
import argparse
import hashlib
import json

import numpy as np

from array_motion import evidence
from channel_stress import fixtures
from modulation import MID, Modulation, Weighted, WINDOW
from online import powers, score


def metrics(frame, levels):
    p = abs(np.fft.rfft(frame*WINDOW)[MID])**2
    total = p.sum()
    levels.append(total)
    del levels[:-101]
    mean = np.mean(levels)
    return [np.std(levels)/mean if mean else 0., total,
            p.max()/total if total else 0., total**2/(p@p) if total else 0.]


def observe(pair, flags, quiet):
    w, mod = Weighted(quiet), Modulation(quiet)
    padded = np.pad(pair, ((0, 160), (0, 0))).reshape(-1, 160, 2)
    levels, frames, samples = [], [], []
    previous = np.zeros(160)
    for i, (hop, active) in enumerate(zip(padded, flags)):
        w.process(hop, active)
        samples.append(mod.process(hop, active))
        if active:
            values = metrics(np.r_[previous, hop[:, 0]], levels)
            vote = values[0] > 1
            original = not w.band[MID].any()
            if ((original or vote) != (not mod.band[MID].any())
                    or not np.allclose(levels, mod.levels, rtol=1e-12, atol=1e-10)):
                raise ValueError("state mismatch")
            frames.append([i, *[round(float(x), 7) for x in values], int(vote), int(original)])
        else:
            levels.clear()
        previous = hop[:, 0]
    if len(samples) != len(padded) or not frames:
        raise ValueError("missing frames")
    return np.concatenate(samples[1:]), frames


def run():
    if metrics(np.zeros(320), []) != [0.]*4:
        raise ValueError("silence")
    fixed = evidence("72.results", "6b1549e74402617c667f6b1a96487641bf05ae6f58dad52fe4c60cc75b310281")["development"]
    controls = {(r["case"], r["start"], r["kind"], r["scale"]): r
                for r in fixed["rows"] if r["mode"] == "lag0"}
    rows = []
    for k, start, motion, flags, quiet, original, filtered in fixtures():
        for kind, scale, voice in (("motion", 0, original), ("original", 1, original),
                                   ("original", .5, original), ("mid", 1, filtered), ("mid", .5, filtered)):
            near = scale*voice
            pair = motion+near[:, None]
            y, frames = observe(pair, flags, quiet)
            row = dict(case=k, start=start, kind=kind, scale=scale, frames=frames)
            if scale:
                old = controls.pop((k, start, kind, scale))
                delta = score(y, near)-score(pair[:, 0], near)
                if (hashlib.sha256(pair.astype("<f8").tobytes()).hexdigest() != old["sha256"]
                        or abs(delta-old["delta"]) > 1e-10 or bool(delta >= -.3) != old["met"]):
                    raise ValueError("injection drift")
                row["delta"] = delta
                if [f[0] for f in frames] != [f[0] for f in background]:
                    raise ValueError("activity drift")
                row["higher"] = (np.array(frames)[:, 1:5] > np.array(background)[:, 1:5]).sum(0).tolist()
            else:
                background = frames
                drop = 10*np.log10(powers(pair[:, 0])/powers(y))
                prior = next(r for r in fixed["drops"] if (r["case"], r["start"]) == (k, start))
                if not np.allclose(drop, prior["drop"], atol=1e-10, rtol=0):
                    raise ValueError("motion drift")
                row["drop"] = drop.tolist()
            rows.append(row)
    if controls or len(rows) != 20:
        raise ValueError("coverage")
    return dict(columns=["hop", "cv", "power", "peak_fraction", "effective_bins", "vote", "w"], rows=rows)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(run(), allow_nan=False))
