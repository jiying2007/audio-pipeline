"""ONLINE-24. Local-only band attribution, without storing waveforms."""
import argparse
import json

import numpy as np

from online import (RATE, Spatial, activity, cases, estimate, observation,
                    powers, run, score, spectrum)


def render(pair, flags, quiet, state_type=Spatial, band=None):
    state = state_type(quiet, "mean")
    if band is not None:
        state.band[:] = False
        state.band[band] = True
    padded = np.pad(pair, ((0, 160), (0, 0))).reshape(-1, 160, 2)
    if len(flags) != len(padded):
        raise ValueError("activity mismatch")
    return np.concatenate([state.process(x, f) for x, f in zip(padded, flags)][1:])


def losses(pair, flags, quiet, near, state_type, diagnose):
    x = pair[:, 0].copy()
    y = render(pair, flags, quiet, state_type)
    delta = score(y, near)-score(x, near)
    projection = 20*np.log10(abs((near @ y)/(near @ x)))
    row = dict(delta=delta, projection_db=projection, residual_db=projection-delta,
               met=bool(delta >= -.3))
    if diagnose:
        mid, high = [render(pair, flags, quiet, state_type, band)
                     for band in (slice(20, 68), slice(68, 150))]
        err = max(abs(y-run(pair, flags, quiet, "mean")).max(), abs(y-mid-high+x).max())
        if err > 1e-8:
            raise ValueError("invalid band decomposition")
        row.update(mid=score(mid, near)-score(x, near),
                   high=score(high, near)-score(x, near), error=err)
    return row


def evaluate(state_type=Spatial, diagnose=True):
    records = {c["case"]: (p, m.astype(float, order="F"))
               for c, p, m, _ in cases((1, 2, 5, 9, 10, 13))}
    rows = []
    for k in (5, 13):
        path, raw = records[k]
        still = records[k-4][1][4*RATE:5*RATE]
        quiet = estimate(observation(still, spectrum, "mean"), "mean")
        for start, voice in ((5, 8), (4, 9)):
            motion = raw[start*RATE:(start+1)*RATE]
            flags = activity(path, start)
            y = render(motion, flags, quiet, state_type)
            drop = 10*np.log10(powers(motion[:, 0])/powers(y))
            original = records[k-3][1][voice*RATE:(voice+1)*RATE, 0]
            z = np.fft.rfft(original)
            z[:1000] = z[3400:] = 0
            filtered = np.fft.irfft(z)
            filtered *= max(abs(original))/max(abs(filtered))
            trials = []
            for kind, near in (("original", original), ("mid", filtered)):
                for lag in (0, 1, 2):
                    pair = np.column_stack((near, np.pad(near, (lag, 0))[:RATE]))
                    for scale in (1, .5):
                        mix = motion+scale*pair
                        if not np.isfinite(mix).all() or abs(mix).max() > 32767:
                            raise ValueError("invalid mixture")
                        r = losses(mix, flags, quiet, near, state_type, diagnose)
                        trials.append(dict(kind=kind, lag=lag, scale=scale, **r))
            rows.append(dict(case=k, start=start, drop=drop.tolist(), trials=trials))
    if len(rows) != 4 or sum(len(r["trials"]) for r in rows) != 48:
        raise ValueError("incomplete development set")
    return rows


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(evaluate(), allow_nan=False))
