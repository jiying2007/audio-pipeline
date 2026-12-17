"""FE-F10-88. Reconstruct long and short decisions independently of C."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from continuous_motion import RATE, digest, drop, evidence, fixtures, score, variants
from follow_motion import WINDOW, correlation


def observe(exe, pair, quiet, cal, expected):
    mid, upper = cal["background"], cal["high"]
    raw = np.pad(pair, ((160, 160), (0, 0))).astype("=f4")
    data = quiet.astype("=f4").tobytes()+np.array([mid, upper], dtype="=f8").tobytes()
    data += b"".join(bytes([1])+z.tobytes() for z in raw[160:].reshape(201, 320))
    p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
    out = np.frombuffer(p.stdout, dtype="=f4").reshape(201, 161)
    if p.stderr or not np.isfinite(out).all():
        raise ValueError("probe")
    frames = np.lib.stride_tricks.sliding_window_view(raw.astype(float), 320, axis=0)[::160]
    peak, sign = np.array([correlation(f.T) for f in frames]).T
    spectrum = abs(np.fft.rfft(frames[:, 0]*WINDOW))**2
    level = spectrum[:, 20:68].sum(1)
    high = spectrum[:, 68:150].sum(1)

    def conditions(size):
        stop = np.arange(1, 202)
        start = np.maximum(0, stop-size)

        def mean(x):
            s = np.r_[0., np.cumsum(x)]
            return (s[stop]-s[start])/(stop-start)

        w = mean(peak)
        spatial = np.maximum(w, abs(mean(sign))*np.sqrt(np.maximum(w, 0))) >= 1/np.sqrt(2.)
        power = mean(level) > 2*mid*np.maximum(1., mean(high)/upper)
        return spatial, power

    w, power = conditions(101)
    short, hot = conditions(10)
    vote = np.select([w, power, short & hot], [1, 2, 2], default=0)
    added = np.flatnonzero(~w & ~power & short & hot).tolist()
    if not np.array_equal(out[:, 160], vote) or added != expected["added"]:
        raise ValueError("vote drift")
    # W/P take precedence, then added, power-only, spatial-only or neither.
    tags = np.select([w, power, short & hot, hot, short], list("WPAGS"), default="-")
    bits = w.astype(int)*8+power*4+short*2+hot
    return out[1:, :160].astype(float).ravel(), "".join(tags[1:]), "".join(format(v, "x") for v in bits)


def run(exe):
    prior = evidence("87.results", "875890d1ddce2d1a2d3a0679cf28707140a5078d51ae27928f5ada55b6a268de")["adjacent"]
    control = {r["sha256"]: r for r in prior["rows"]}
    training = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    windows = {(k, t): z for k, t, *z in fixtures()}
    pure, rows = [], []
    for cal in training["calibration"]:
        k = cal["case"]
        noise = np.concatenate([windows[k, t][0] for t in (4, 5)])
        quiet = windows[k, 4][2]
        before = [r for r in prior["drops"] if r["case"] == k]
        if len(before) != 2 or not all(windows[k, t][1].all() for t in (4, 5)):
            raise ValueError("coverage")
        base, tags, bits = observe(exe, noise, quiet, cal, before[0])
        for r in before:
            a = (r["start"]-4)*RATE
            if drop(noise[a:a+RATE], base[a:a+RATE]) != r["drop"][1]:
                raise ValueError("motion")
        pure.append(dict(case=k, tags=tags, bits=bits))
        for t in (4, 5):
            a = (t-4)*RATE
            region = slice(a, a+RATE)
            for kind, voice in zip(("original", "mid"), windows[k, t][3:]):
                for scale in (1, .5):
                    v = voice*scale
                    for mode, other in variants(v):
                        pair = noise.copy()
                        pair[region] += np.column_stack((v, other))
                        key = digest(pair[region].astype("<f8"))
                        ref = control.pop(key)
                        y, tags, bits = observe(exe, pair, quiet, cal, ref)
                        delta = score(y[region], v)-score(pair[region, 0], v)
                        if delta != ref["delta"][1]:
                            raise ValueError("score")
                        row = dict(case=k, start=t, kind=kind, mode=mode, scale=scale,
                                   sha256=key, tags=tags, bits=bits, delta=delta)
                        if t == 4:
                            row["after"] = drop(noise[RATE:], y[RATE:])
                            if row["after"] != ref["after"][1]:
                                raise ValueError("tail")
                        rows.append(row)
    if control or len(rows) != 128 or len(pure) != 2:
        raise ValueError("coverage")
    return dict(rows=rows, pure=pure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    print(json.dumps(run(parser.parse_args().program), allow_nan=False))
