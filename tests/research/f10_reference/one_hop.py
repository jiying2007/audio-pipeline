"""FE-F10-119. Paired counterfactual on the fixed 157-hop collision."""
import json
from pathlib import Path
import sys

import numpy as np

from decision_audit import conditions, votes
from follow_motion import WINDOW, correlation
from onset_sweep import RATE, activity, bands, cases, evidence, fixtures, measure, render, variants


def audit(pair, cal, frames):
    x = np.pad(pair, ((0, 160), (0, 0))).astype("=f4")
    payload = b"".join(bytes([1])+row.tobytes() for row in x.reshape(-1, 320))
    bits = conditions(payload, cal["background"], cal["high"])
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(x.astype(float), ((160, 0), (0, 0))), 320, axis=0)[::160]
    p = abs(np.fft.rfft(windows[:, 0]*WINDOW))**2

    def mean(a, b):
        return np.lib.stride_tricks.sliding_window_view(p[:, a:b].sum(1), 10).mean(1)

    factor = np.maximum(1., mean(68, 150)/cal["high"])
    q = mean(20, 68)/cal["background"]/factor
    for skip, y in enumerate(frames[1:]):
        adjusted = bits.copy()
        for i in range(10, len(bits)):
            j = i-9
            if (bits[i] in (5, 13) and q[j] > 2 and q[j] > q[j-1]+.2
                    and (factor[j] <= factor[j-1] or (skip and i == 157))):
                adjusted[i] |= 2
        if not np.array_equal(votes(adjusted, 19)[1:], y[:, 160]):
            raise ValueError("vote reconstruction")
    if frames[1][:156].tobytes() != frames[2][:156].tobytes():
        raise ValueError("pre-intervention drift")
    trace = []
    for i in range(156, 168):
        corr, sign = correlation(windows[i].T)
        trace.append(dict(hop=i, bits=bits[i], q=float(q[i-9]), factor=float(factor[i-9]),
                          correlation=float(corr), sign=int(sign),
                          votes=[int(y[i-1, 160]) for y in frames]))
    return dict(trace=trace, changed=[(np.flatnonzero(y[:, 160] != frames[1][:, 160])+1).tolist()
                                      for y in (frames[0], frames[2])])


def run(programs):
    if len(programs) != 6:
        raise ValueError("expected three pairs of builds")
    source = evidence("118.results", "52c68e6ccfe7c8a350bc1cc4a874a5c2e285f699035a412d25f5fd5e61837beb")["development"]
    old = {r["mode"]: r for r in source["rows"]
           if (r["hop"], r["case"], r["kind"], r["scale"], r["lead"]) == (157, 5, "mid", .5, 1)}
    calibration = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")
    cal = next(r for r in calibration["development"]["calibration"] if r["case"] == 5)
    _, folder, raw, _ = next(iter(cases((5,))))
    if not all(activity(folder, t).all() for t in range(4, 8)):
        raise ValueError("motion")
    windows = {(k, t): z for k, t, *z in fixtures()}
    quiet = windows[5, 4][2]
    noise = raw[4*RATE:4*RATE+330*160].astype(float)
    lead = noise.copy()
    lead[:RATE] += windows[5, 4][4][:, None]
    voice = .5*windows[5, 5][4]
    start = 157*160

    def play(pair):
        records = [render(programs[j:j+2], quiet, cal, pair) for j in (0, 2, 4)]
        frames = [r[0] for r in records]
        return frames, dict(sha256=records[0][1], **audit(pair, cal, frames))

    controls, motion = play(lead)
    motion["drop"] = [(10*np.log10(bands(noise[RATE:2*RATE, 0]) /
                      bands(y[100:200, :160].astype(float).ravel()))).tolist() for y in controls]
    rows = []
    for mode, other in variants(voice):
        pair = lead.copy()
        pair[start:start+RATE] += np.column_stack((voice, other))
        frames, row = play(pair)
        ref = old.pop(mode)
        if row["sha256"] != ref["sha256"]:
            raise ValueError("input drift")
        scores = [measure(y, pair, noise, start, voice) for y in frames]
        for i, expected in enumerate(ref["scores"]):
            for name, value in expected.items():
                if not np.allclose(value, scores[i][name], rtol=0, atol=1e-9):
                    raise ValueError("baseline drift")
        for control, y in zip(controls, frames):
            if control[:156].tobytes() != y[:156].tobytes():
                raise ValueError("injection prefix")
        rows.append(dict(row, mode=mode, scores=scores))
    if old or len(rows) != 8:
        raise ValueError("coverage")
    return dict(motion=motion, rows=rows)


if __name__ == "__main__":
    print(json.dumps(run([Path(p) for p in sys.argv[1:]]), allow_nan=False))
