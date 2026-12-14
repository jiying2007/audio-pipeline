"""Offline FE-F10-124. Force one restart when all shifted bursts have begun."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_onset_phase import RATE, cases, evidence, fixtures, measure, render, variants
from onset_sweep import bands


def run(programs, dry):
    source = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    prior = evidence("123.results", "5b5f51177f6585fd272240e7391e093555f65707f842ea672f0a6b25212e47db")["development"]
    losses = [r for r in source if r["scores"][0]["delta"] >= -.3 > r["scores"][1]["delta"]]
    keys = [r["sha256"] for r in [prior["control"]]+prior["rows"]]
    if len(losses) != 20 or keys[1:] != [r["sha256"] for r in losses]:
        raise ValueError("loss set")
    if dry:
        return dict(views=len(keys))
    data = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")
    cal, = [c for c in data["development"]["calibration"] if c["case"] == 5]
    raw, = [raw for c, _, raw, _ in cases((5, 13)) if c["case"] == 5]
    windows = {t: w for k, t, *w in fixtures() if k == 5}
    noise = raw[4*RATE:4*RATE+330*160].astype(float)
    lead = noise.copy()
    lead[:RATE] += windows[4][4][:, None]
    voice = .5 * windows[5][4]
    other = dict(variants(voice))
    rows = []
    for key, row in zip(keys, [None]+losses):
        pair = lead.copy()
        if row:
            start = 157*160+row["offset"]
            pair[start:start+RATE] += np.column_stack((voice, other[row["mode"]]))
        before, after = [render(programs[j:j+2], windows[4][2], cal, pair) for j in (0, 2)]
        a, b = before[0], after[0]
        if before[1] != key or after[1] != key or a[:158].tobytes() != b[:158].tobytes():
            raise ValueError("input or prefix drift")
        if a[158, 160] != 0 or b[158, 160] != 2:
            raise ValueError("intervention vote")
        if row:
            scores = [measure(y, pair, noise, start, voice) for y in (a, b)]
            if scores[0] != row["scores"][1]:
                raise ValueError("baseline drift")
            rows.append(dict(sha256=key, offset=row["offset"], mode=row["mode"], scores=scores))
        else:
            motion = [(10*np.log10(bands(noise[RATE:2*RATE, 0]) /
                       bands(y[100:200, :160].astype(float).ravel()))).tolist() for y in (a, b)]
    return dict(motion=motion, rows=rows, met=all(r["scores"][1]["delta"] >= -.3 for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", nargs=4, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.programs, args.dry_run), allow_nan=False))
