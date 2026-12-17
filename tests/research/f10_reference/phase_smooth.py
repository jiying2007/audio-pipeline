"""FE-F10-48. Trailing quadratic phase fit on a stable dominant bin."""
import argparse
from collections import deque
import json
from pathlib import Path

import numpy as np

from power_analysis import ROOT, candidate, compare, fixed, limit, measure, stress
from array_motion import evidence
from array_transfer import capture, windows


class Smoother:
    weights = np.linalg.pinv(np.vander(np.arange(-10., 1.), 3))[-1]

    def __init__(self):
        self.bin = 0
        self.history = deque(maxlen=11)
        self.count = 0

    def step(self, frame, active):
        if not active:
            self.bin = 0
            self.history.clear()
            return frame
        z = np.fft.rfft(frame)
        k = 1+np.argmax(abs(z[1:-1]))
        if k != self.bin or not abs(z[k]):
            self.history.clear()
            self.bin = k
        if not abs(z[k]):
            return frame
        self.history.append(np.angle(z[k]))
        if len(self.history) < 11:
            return frame
        self.count += 1
        z[k] = abs(z[k])*np.exp(1j*(self.weights@np.unwrap(self.history)))
        return np.fft.irfft(z).astype(np.float32)


def check():
    state = Smoother()
    for i in range(20):
        data = np.sin(2*np.pi*5*np.arange(160)/160+.7*i+.01*i*i)
        if not np.allclose(state.step(data, True), data, atol=1e-6):
            raise ValueError("phase unwrap")
    if state.count != 10:
        raise ValueError("wrong history")
    state.step(data, False)
    if state.history:
        raise ValueError("stale phase")
    state.step(data, True)
    state.step(np.sin(2*np.pi*4*np.arange(160)/160), True)
    if len(state.history) != 1:
        raise ValueError("peak change")
    state.step(np.zeros(160), True)
    if state.history:
        raise ValueError("silence")


def apply(program, base, peak):
    parent, _ = limit(program, base, peak)
    maximum = (base.astype(float)**2).sum(axis=1)*10**.03
    mask = (peak.astype(float)**2).sum(axis=1) > maximum
    state = Smoother()
    out = np.stack([state.step(x, flag) for x, flag in zip(parent, mask)])
    if (not np.isfinite(out).all() or np.any((out.astype(float)**2).sum(axis=1) > maximum)
            or out[~mask].tobytes() != parent[~mask].tobytes()):
        raise ValueError("invalid output")
    return parent, out, state.count


def seam(out):
    y = out[201:].astype(float)
    return np.mean((y[1:, 0]-y[:-1, -1])**2)/np.mean(np.diff(y, axis=1)**2)


def run(program, paths):
    check()
    stress(program)
    rows = []
    for record in evidence("44.results", "db0daa2d870ad4269a3be2824a6925d41b66a32be761e8f7a82b18a831d3386e")["development"]["rows"]:
        backend, profile, scene = (record[k] for k in ("backend", "profile", "scene"))
        path = paths[("MDF", "NLMS").index(backend)]
        data, base, x = fixed(path/"reference", profile, scene)
        peak = candidate(path, data)[0][:, :160]
        parent, out, count = apply(program, base, peak)
        a, b, c = [measure(y, x*32768, 0, 1) for y in (base, parent, out)]
        if a != record["normal"] or b != record["candidate"]:
            raise ValueError("control drift")
        altered = np.frombuffer(data, np.float32).reshape(400, 323).copy()
        altered[250:, 3:] = 0
        other = candidate(path, altered.tobytes())[0][:, :160]
        if apply(program, base, other)[1][:250].tobytes() != out[:250].tobytes():
            raise ValueError("future leak")
        rows.append(dict(backend=backend, profile=profile, scene=scene, frames=count,
                         normal=a, candidate=c, seam=seam(out), parent_seam=seam(parent),
                         met=compare(scene, a, c)))
    return dict(rows=rows, met=len(rows) == 24 and all(r["met"] for r in rows))


def validation(program, paths, ami, arrays):
    lock = evidence("45_INPUTS", "a7c18f71234f9f871f99cd49f2db816d572f693234ea6243ef3228a2babe9fbf")
    old = evidence("45.results", "662557faa36901da11caccfbbcc417582d1544180f24ad04d2a7d20602e498ca")["evaluation"]
    controls = {(r["clip"], r["peak"], r["backend"], r["profile"]):r for r in old["rows"]}
    rows = []
    for info, pair in windows(ami, arrays, lock["audio"]):
        if pair is None:
            continue
        for amp in (750, 3000):
            near = np.rint(amp*pair[:, 0])
            x = near[:-160]/32768

            def score(y):
                v = y[201:].astype(float).ravel()
                return np.array([np.sum(x*v), np.sum((x-v)**2)])/np.sum(x*x)

            for backend, path in zip(("MDF", "NLMS"), paths):
                for profile in ("call", "assistant"):
                    prior = controls.pop((info["sha256"], amp, backend, profile))
                    signal = capture(path, profile, np.pad(near, (32000, 0)))
                    base = signal[:, 323:]
                    peak = candidate(path, signal[:, :323].tobytes())[0][:, :160]
                    parent, out, count = apply(program, base, peak)
                    if np.max(abs(score(parent)-score(base)-prior["deltas"]["delay"])) > 1e-10:
                        raise ValueError("array control drift")
                    rows.append(dict(backend=backend, profile=profile, clip=info["sha256"], peak=amp,
                                     frames=count, delta=(score(out)-score(base)).tolist()))
    if controls or len(rows) != 64:
        raise ValueError("array coverage")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", type=Path, nargs=2)
    parser.add_argument("--validation", type=Path, nargs=2)
    args = parser.parse_args()
    if args.validation:
        result = validation(args.program, args.paths, *args.validation)
    else:
        result = run(args.program, args.paths)
    print(json.dumps(result, allow_nan=False))
