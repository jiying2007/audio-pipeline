"""FE-F10-123. Reconstruct decisions on all newly failed phase shifts."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_onset_phase import RATE, cases, evidence, fixtures, measure, render, variants
from decision_audit import conditions, votes
from follow_motion import WINDOW


def trace(pair, cal, outputs):
    x = np.pad(pair, ((0, 160), (0, 0))).astype("=f4")
    payload = b"".join(bytes([1])+row.tobytes() for row in x.reshape(-1, 320))
    bits = conditions(payload, cal["background"], cal["high"])
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(x[:, 0].astype(float), (160, 0)), 320)[::160]
    p = abs(np.fft.rfft(windows*WINDOW))**2

    def power(a, b):
        return np.lib.stride_tricks.sliding_window_view(p[:, a:b].sum(1), 10).mean(1)

    high = np.maximum(1., power(68, 150)/cal["high"])
    q = power(20, 68)/cal["background"]/high
    adjusted = bits.copy()
    for i in range(10, len(bits)):
        j = i-9
        if (bits[i] in (5, 13) and q[j] > 2 and q[j] > q[j-1]+.2
                and (high[j] <= high[j-1] or q[j] > 2*q[j-1])):
            adjusted[i] |= 2
    for arm, expected in enumerate((votes(bits, len(bits)+1), votes(adjusted, 19))):
        if not np.array_equal(expected[1:], outputs[arm][:, 160]):
            raise ValueError("decision mismatch")
    changed = np.flatnonzero(outputs[0][:, 160] != outputs[1][:, 160])+1
    if not len(changed):
        raise ValueError("missing divergence")
    first = int(changed[0])
    history = []
    for i in range(first-1, first+5):
        history.append(dict(hop=i, bits=bits[i], q=float(q[i-9]), high=float(high[i-9]),
                            votes=[int(y[i-1, 160]) for y in outputs]))
    return dict(changed=changed.tolist(), history=history)


def audit(programs, dry):
    old = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    losses = [r for r in old if r["scores"][0]["delta"] >= -.3 > r["scores"][1]["delta"]]
    if len(losses) != 20:
        raise ValueError("loss count")
    if dry:
        return dict(losses=len(losses))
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
    for row in [None]+losses:
        pair = lead.copy()
        if row:
            start = 157*160+row["offset"]
            pair[start:start+RATE] += np.column_stack((voice, other[row["mode"]]))
        outputs = []
        for j in range(2):
            y, key = render(programs[2*j:2*j+2], windows[4][2], cal, pair)
            if row and (key != row["sha256"] or measure(y, pair, noise, start, voice) != row["scores"][j]):
                raise ValueError("score drift")
            outputs.append(y)
        rows.append(dict(sha256=key, onset=start if row else None, **trace(pair, cal, outputs)))
    return dict(control=rows[0], rows=rows[1:])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", nargs=4, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(audit(args.programs, args.dry_run), allow_nan=False))
