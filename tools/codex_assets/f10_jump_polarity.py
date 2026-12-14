"""FE-F10-190. Change only the near-end polarity on the development jump set."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_jump_components import compare, evidence, measure, packed, pinned, run, signals, wave


def split(p, n, e, x):
    energy = np.sum(x*x)
    if energy <= 0 or not (p.shape == n.shape == e.shape == x.shape):
        raise ValueError("unpaired or silent")
    positive, negative = p-e-x, n-e+x
    odd = (p-n)/2-x
    even = (p+n)/2-e
    def power(v):
        return np.sum(v*v)/energy
    paired = (power(positive)+power(negative))/2
    mixed = (power(p-x)+power(n+x))/2
    cross = 2*np.sum(even*e)/energy
    if not np.allclose([paired, mixed], [power(odd)+power(even), paired+power(e)+cross],
                       rtol=0, atol=1e-10):
        raise ValueError("closure")
    return np.array([power(odd), power(even), paired, power(e), cross, mixed, power(positive)])


def check():
    x = np.array([1., -1.])
    for offset in (0, 2):
        y = x*offset
        a = split(2*x+y, y, x, x)
        if not np.array_equal(a[:3], [0, offset**2, offset**2]):
            raise ValueError("parity")
    try:
        split(x, x, x, 0*x)
    except ValueError:
        return
    raise ValueError("silent target accepted")


def evaluate(root, san, dry_run):
    check()
    pinned(root, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    source = evidence("189.results", "db0e28d8a122bb7cad4cdac236eca9fd494befdd3634b5601ac390b07a27ad05")
    cases = [r for r in source["development"]["rows"] if r["scene"] == "jump"]
    if len(cases) != 20:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(cases))
    rows, controls = [], {}
    mic, ref, _ = signals("jump")
    raw = packed(mic, ref)
    for r in cases:
        backend, profile, hz = r["backend"], r["profile"], r["hz"]
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        key = backend, profile
        if key not in controls:
            controls[key] = run(exe, profile, raw)
        e = controls[key]
        x = wave(hz)[2]
        traces, scores = [], []
        for target in (x, -x):
            data = packed(mic+target, ref)
            y = run(exe, profile, data)
            if raw[:128000] != data[:128000] or y[:200].tobytes() != e[:200].tobytes():
                raise ValueError("prefix")
            traces.append(y)
            scores.append([measure(y["audio"][:, arm], target, 0, 1) for arm in (0, 3)])
        if scores[0] != r["scores"]:
            raise ValueError("positive drift")
        values = []
        for i, arm in enumerate((0, 3)):
            streams = [t["audio"][301:, arm].astype(float).ravel() for t in (*traces, e)]
            a = split(*streams, x[48000:63840]/32768)
            if abs(a[-1]-r["parts"][i][3]) > 1e-10:
                raise ValueError("paired error drift")
            values.append(a)
        delta = values[1]-values[0]
        rows.append(dict(backend=backend, profile=profile, hz=hz,
                         positive=compare("weak", *scores[0]), negative=compare("weak", *scores[1]),
                         negative_scores=scores[1], parts=np.array(values).tolist(),
                         change=delta.tolist(), pattern=bool(delta[2]>0 and delta[0]<0 and delta[1]>0)))
    count = sum(r["pattern"] and r["backend"] == "MDF" for r in rows)
    return dict(met=count >= 8, columns=["odd_error", "even_energy", "paired_mean",
                "echo_energy", "cross", "mixed_mean", "paired_positive"], rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
