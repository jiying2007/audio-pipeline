"""FE-F10-68: local one-factor second-microphone speech perturbations."""
import argparse
import hashlib
import json

import numpy as np

from motion_components import split
from array_motion import evidence
from online import RATE, activity, cases, estimate, observation, powers, score, spectrum


def variants(v):
    yield "lag0", v
    yield "half", v/2
    yield "quarter", v/4
    for k in (1, 2, 3):
        yield "lag"+str(k), np.pad(v, (k, 0))[:RATE]
    yield "reflection", v+.5*np.pad(v, (80, 0))[:RATE]
    yield "inverted", -v


def fixtures():
    records = {c["case"]: (p, m.astype(float, order="F")) for c, p, m, _ in cases((1, 2, 5, 9, 10, 13))}
    for k in (5, 13):
        folder, raw = records[k]
        quiet = estimate(observation(records[k-4][1][4*RATE:5*RATE], spectrum, "mean"), "mean")
        for start, t in ((5, 8), (4, 9)):
            motion = raw[start*RATE:(start+1)*RATE]
            original = records[k-3][1][t*RATE:(t+1)*RATE, 0]
            z = np.fft.rfft(original)
            z[:1000] = z[3400:] = 0
            filtered = np.fft.irfft(z)
            filtered *= max(abs(original))/max(abs(filtered))
            yield k, start, motion, activity(folder, start), quiet, original, filtered


def run():
    prior = evidence("67.results", "93859436183af258507bb94c6f4afa3e8117ba957751b7ba96f6f14ebf688201")
    controls = {(r["case"], r["start"], r["kind"], r["scale"], "lag"+str(r["lag"])): r
                for r in prior["development"]}
    rows, drops = [], []
    for k, start, motion, flags, quiet, original, filtered in fixtures():
        x = motion[:, 0]
        y = split(motion, np.zeros_like(motion), flags, quiet)[0]
        drop = 10*np.log10(powers(x)/powers(y))
        old = next(r for r in prior["drops"] if (r["case"], r["start"]) == (k, start))
        if not np.allclose(drop, old["drop"], atol=1e-10, rtol=0):
            raise ValueError("motion drift")
        drops.append(dict(case=k, start=start, drop=drop.tolist()))
        for kind, v in (("original", original), ("mid", filtered)):
            for scale in (1, .5):
                near = scale*v
                base = score(x+near, near)
                for mode, other in variants(near):
                    speech = np.column_stack((near, other))
                    mixed = motion+speech
                    row = dict(case=k, start=start, kind=kind, scale=scale, mode=mode,
                               sha256=hashlib.sha256(mixed.astype("<f8").tobytes()).hexdigest())
                    if abs(mixed).max() > 32767:
                        rows.append(dict(row, met=False, overflow=True))
                        continue
                    y, n, s, err, count = split(motion, speech, flags, quiet)
                    delta = score(y, near)-base
                    key = k, start, kind, scale, mode
                    if key in controls:
                        old = controls.pop(key)
                        if abs(delta-old["delta"]) > 1e-10 or count != old["protected"]:
                            raise ValueError("control drift")
                    rows.append(dict(row, delta=delta, noise_only=score(n+near, near)-base,
                                     speech_only=score(x+s, near)-base, protected=count,
                                     error=err, met=bool(delta >= -.3)))
    if controls or len(rows) != 128 or len(drops) != 4:
        raise ValueError("coverage")
    return dict(rows=rows, drops=drops)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(run(), allow_nan=False))
