"""Attribute a change of normalized midband power on frozen development data."""
import json
from pathlib import Path
import sys

import numpy as np

import burst_rise as replay


def decompose(payload, mid, high, original):
    channel = np.frombuffer(payload, np.uint8).reshape(301, 1281)[:, 1:].copy()
    x = channel.view("=f4").reshape(-1, 2)[:, 0].astype(float)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (160, 0)), 320)[::160]
    power = abs(np.fft.rfft(frames * replay.WINDOW))**2

    def average(a, b):
        return np.lib.stride_tricks.sliding_window_view(power[:, a:b].sum(1), 10).mean(1)

    m = average(20, 68) / mid
    d = 1 / np.maximum(1., average(68, 150) / high)
    q = np.asarray(original)
    dm = np.diff(m) * (d[:-1]+d[1:]) / 2
    dd = np.diff(d) * (m[:-1]+m[1:]) / 2
    if not (np.allclose(m*d, q, rtol=0, atol=1e-10)
            and np.allclose(dm+dd, np.diff(q), rtol=0, atol=1e-10)):
        raise ValueError("power identity")
    rows = []
    for hop in range(150, 200):
        i = hop-9
        fixed = m[i]*d[i-1]
        rows.append(dict(hop=hop, q=float(q[i]), prior=float(q[i-1]),
                         mid=float(dm[i-1]), normalization=float(dd[i-1]),
                         fixed=float(fixed), event=bool(q[i] > 2 and q[i] > q[i-1]+.2),
                         fixed_event=bool(fixed > 2 and fixed > q[i-1]+.2)))
    return rows


def audit(program):
    base = replay.replay.evidence("96.results", "8578b07f290fc75e74531556afba0916feae3cdcdc0a685a1d5fa279bd8b95c2")
    original = replay.trace
    observations = {}

    def observe(payload, mid, high):
        trace = original(payload, mid, high)
        key = trace["channel"]
        rows = decompose(payload, mid, high, trace["q"])
        if observations.setdefault(key, rows) != rows:
            raise ValueError("inconsistent duplicate")
        return trace

    try:
        replay.trace = observe
        data = replay.run(program)
    finally:
        replay.trace = original
    if any(data[k] != base[k] for k in data) or len(observations) != 20:
        raise ValueError("development replay drift")
    return dict(controls=data["controls"], losses=[r for r in data["groups"] if r["lost"]],
                observations=observations)


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), allow_nan=False))
