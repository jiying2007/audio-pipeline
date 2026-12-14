"""Independent frame-by-frame reconstruction of the frozen FE-F10-17-P detector."""
import argparse
import json
from pathlib import Path

import numpy as np

from freeze import fixed
from period import period


def diagnose(build, data):
    stream = np.frombuffer(data, np.float32).reshape(400, 323)
    _, actual = period(build/"f10_replay", data)
    x = stream[:, 3:163].astype(float)
    power = np.sum(x*x, axis=1)
    a, b = x[:, :-1], x[:, 1:]
    correlation = np.sum(a*b, axis=1)/np.sqrt(
        np.maximum(np.sum(a*a, axis=1)*np.sum(b*b, axis=1), 1e-30))
    loud = power > 160e-7
    valid = loud & (correlation > .9)
    cross = np.sum(x[:-1]*x[1:], axis=1)/np.sqrt(np.maximum(power[:-1]*power[1:], 1e-30))
    eligible = np.zeros(400, bool)
    predicted = np.zeros(400, bool)
    for i in range(10, 400):
        if valid[i-10:i+1].all():
            eligible[i] = True
            change = cross[i-5:i].mean()-cross[i-10:i-5].mean()
            predicted[i] = abs(change) > .05 and stream[i, 2] == 0
    if not np.array_equal(actual, predicted):
        raise ValueError("C gate mismatch")
    return {k:int(v[200:].sum()) for k,v in
            (("power", loud), ("continuous", valid), ("eligible", eligible), ("extra", actual))}


def experiment(mdf, nlms):
    rows = []
    for backend, folder in (("MDF", mdf), ("NLMS", nlms)):
        for profile in ("call", "assistant"):
            for scene in ("echo", "double", "weak", "tone", "jump"):
                data, _, _ = fixed(folder, profile, scene)
                rows.append(dict(backend=backend, profile=profile, scene=scene, **diagnose(folder, data)))
    ideal = []
    for hz in (200, 263, 320, 400, 640):
        for phase in range(4):
            x = np.zeros((400, 323), np.float32)
            x[:, 0] = .1
            x[:, 1] = 1
            angle = 2*np.pi*hz*np.arange(32000)/16000 + phase*np.pi/4
            x[200:, 3:163] = np.rint(3000*np.sin(angle)).reshape(200, 160)/32768
            ideal.append(dict(hz=hz, phase=phase, **diagnose(mdf, x.tobytes())))
    return dict(rows=rows, ideal=ideal)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mdf", type=Path)
    p.add_argument("nlms", type=Path)
    args = p.parse_args()
    print(json.dumps(experiment(args.mdf, args.nlms), allow_nan=False))
