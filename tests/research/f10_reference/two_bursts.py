"""FE-F10-94: local motion with a paired prior speech intervention."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from paired_training import (RATE, activity, cases, digest, evidence, fixtures, packed,
                             play, powers, score, variants)


def bands(x):
    if len(x) not in (RATE, RATE//2):
        raise ValueError("length")
    p = abs(np.fft.rfft(x*np.hanning(len(x))))**2
    a, b, c = [hz*len(x)//RATE for hz in (1000, 3400, 7500)]
    return np.array([p[a:b].sum(), p[b:c].sum()])


def run(programs, check_first=True):
    prior = evidence("90.results", "9d23a98eb0c50a3357aaa776c17dc943de34c68d0dfdde68abf382d8a5262f64")["adjacent"]["rows"]
    known = {r["sha256"]: r for r in prior}
    calibration = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    records = {c["case"]: (folder, raw) for c, folder, raw, _ in cases((5, 13))}
    windows = {(k, t): z for k, t, *z in fixtures()}
    rows, controls = [], []
    onset = 3*RATE//2
    second = slice(onset, onset+RATE)
    gap, end = slice(RATE, onset), slice(onset+RATE, None)
    for cal in calibration["calibration"]:
        k = cal["case"]
        folder, raw = records[k]
        noise = raw[4*RATE:7*RATE].astype(float)
        if (digest(raw[3*RATE:4*RATE, 0].astype("<i2")) != cal["sha256"]
                or not all(activity(folder, t).all() for t in range(4, 7))
                or not np.array_equal(bands(noise[:RATE, 0]), powers(noise[:RATE, 0]))):
            raise ValueError("fixture")
        first = windows[k, 4][4]
        quiet = windows[k, 4][2]
        lead = noise.copy()
        lead[:RATE] += first[:, None]
        ref = known[digest(lead[:RATE].astype("<f8"))]
        if ref["case"] != k or ref["start"] != 4:
            raise ValueError("first")
        before = score(lead[:RATE, 0], first)

        def render(pair):
            payload = packed(pair)
            y, votes = play(programs, quiet, cal["background"], cal["high"], payload)
            y = y.ravel()
            info = dict(sha256=hashlib.sha256(payload).hexdigest())
            for label, region in (("gap", gap), ("end", end)):
                info[label] = (10*np.log10(bands(noise[region, 0])/bands(y[region]))).tolist()
            return y, votes.ravel(), info

        references = []
        for present, pair in enumerate((noise, lead)):
            y, votes, info = render(pair)
            if present:
                info["first"] = score(y[:RATE], first)-before
                if check_first and abs(info["first"]-ref["delta"][1]) > 1e-9:
                    raise ValueError("first score")
            references.append((y, votes))
            controls.append(dict(case=k, present=present, **info))
        for kind, voice in zip(("original", "mid"), windows[k, 5][3:]):
            for scale in (1, .5):
                v = scale*voice
                for mode, other in variants(v):
                    speech = np.column_stack((v, other))
                    key = digest((noise[RATE:2*RATE]+speech).astype("<f8"))
                    source = known.pop(key)
                    if source["case"] != k or source["start"] != 5:
                        raise ValueError("second")
                    arms = []
                    for j, base in enumerate((noise, lead)):
                        pair = base.copy()
                        pair[second] += speech
                        y, votes, info = render(pair)
                        a, b = references[j]
                        if not np.array_equal(a[:onset-160], y[:onset-160]) or not np.array_equal(b[:149], votes[:149]):
                            raise ValueError("prefix drift")
                        active = np.flatnonzero(votes[150:250])
                        delta = score(y[second], v)-score(pair[second, 0], v)
                        arms.append(dict(info, delta=delta, first_vote=int(active[0]) if len(active) else None,
                                         early=int(np.count_nonzero(votes[150:160]))))
                    rows.append(dict(case=k, kind=kind, scale=scale, mode=mode, source=key, arms=arms))
    if len(rows) != 64 or len(controls) != 4 or any(r["start"] != 4 for r in known.values()):
        raise ValueError("coverage")
    return dict(rows=rows, controls=controls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", nargs=2, type=Path)
    print(json.dumps(run(parser.parse_args().programs), allow_nan=False))
