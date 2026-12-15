"""Paired synthetic path-change and weak-near checks, never a tuning set."""
import argparse
import json
from pathlib import Path

import numpy as np

from .echo_verify import execute, packet


def paths():
    rng = np.random.default_rng(2701)
    n = 320*256
    ref = rng.integers(-4000, 4001, n, dtype=np.int16)

    def response():
        taps = rng.normal(size=(960, 2))*np.exp(-np.arange(960)[:, None]/480)
        taps *= 0.65/np.linalg.norm(taps, axis=0)
        return np.column_stack([np.convolve(ref, h)[:n] for h in taps.T])

    a, b = response(), response()
    t = np.arange(n)[:, None]
    weak = rng.integers(-24, 25, a.shape, dtype=np.int16)
    for label, mix in (("static", a), ("step", np.where(t < 100*256, a, b)),
                       ("moving", a+(b-a)*(0.5-0.5*np.cos(t*2*np.pi/(80*256)))),
                       ("weak", a+weak)):
        yield label, ref, np.rint(mix).clip(-32768, 32767).astype("<i2")


def check(build, emulator):
    cmd = ([emulator] if emulator else [])+[build / "echo_run", "partitioned"]
    results = {}
    for label, ref, mic in paths():
        proc, _ = execute(cmd, packet(mic, ref))
        y = np.frombuffer(proc.stdout, "<f8").reshape(mic.shape)
        info = json.loads(proc.stderr)
        if info["accepted"]+info["rejected"] != 320 or not np.isfinite(y).all():
            raise ValueError(label)
        x = mic.astype(float)
        if label == "static":
            clean, control = x, y
        if label == "weak":
            near = x-clean
            v = near[160*256:]
            info["projection"] = float(np.sum(v*(y-control)[160*256:])/np.sum(v*v))
            x, y = clean, y-near
        for start, stop in [(100, 105), (160, 320)]:
            w = slice(start*256, stop*256)
            info[f"db_{start}_{stop}"] = float(10*np.log10((np.sum(x[w]**2)+1)/(np.sum(y[w]**2)+1)))
        results[label] = info
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path, nargs="+")
    parser.add_argument("--emulator", type=Path)
    args = parser.parse_args()
    print(json.dumps({p.name: check(p, args.emulator) for p in args.builds}, allow_nan=False))
