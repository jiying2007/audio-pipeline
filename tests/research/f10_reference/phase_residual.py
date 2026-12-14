"""FE-F10-47. Per-frame offline phase diagnostics, no labels at runtime."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from power_analysis import ROOT, candidate, fixed, limit, measure


def spread(angle):
    resultant = abs(np.mean(np.exp(1j*angle)))
    if not np.isfinite(resultant) or resultant == 0:
        raise ValueError("undefined circular spread")
    return np.sqrt(-2*np.log(min(resultant, 1.)))


def analyze(path, programs, row):
    data, normal, target = fixed(path/"reference", row["profile"], "weak")
    raw = np.frombuffer(data, np.float32).reshape(400, 323)[:, 3:163]
    peak = candidate(path, data)[0][:, :160]
    direction, delay = [limit(exe, normal, peak)[0] for exe in programs]
    if measure(delay, target*32768, 0, 1) != row["candidate"]:
        raise ValueError("candidate drift")
    hp = np.zeros_like(target)
    pole = np.exp(-2*np.pi*80/16000)
    for i in range(1, len(hp)):
        hp[i] = target[i]-target[i-1]+pole*hp[i-1]
    result = dict(backend=row["backend"], profile=row["profile"])
    for window, start, stop in (("onset", 200, 210), ("late", 300, 399)):
        x = target.reshape(400, 160)[start:stop]
        t = np.arange(start*160, stop*160).reshape(-1, 160)/16000
        q = np.cos(2*np.pi*(211*t+13*t*t))
        norm = np.linalg.norm(x, axis=1)
        u = x/norm[:, None]
        v = q-(u*q).sum(axis=1)[:, None]*u
        v /= np.linalg.norm(v, axis=1)[:, None]
        weight = norm/(norm@norm)
        phases, sigma = {}, {}
        for label, source, offset in (("hp", hp.reshape(400, 160), 0), ("aec", raw, 0),
                                      ("ema", normal, 1), ("peak", peak, 1),
                                      ("direction", direction, 1), ("delay", delay, 1)):
            y = source[start+offset:stop+offset].astype(float)
            a = np.sum(y*u, axis=1)
            b = np.sum(y*v, axis=1)
            radius = np.hypot(a, b)
            if not np.all(radius > 0):
                raise ValueError("undefined phase")
            angle = np.arctan2(b, a)
            phases[label] = angle.tolist()
            sigma[label] = spread(angle)
            if label == "ema":
                ceiling = np.linalg.norm(y, axis=1)*10**.015
            if label != "delay":
                continue
            length = np.linalg.norm(y, axis=1)
            components = np.array([radius-a, length-radius, ceiling-length])*weight
            relative = weight@a-row["normal"][window]["projection"]
            check = row["candidate"][window]["projection"]
            if (np.min(components) < -1e-10 or abs(check-weight@a) > 1e-10 or
                    abs(components.sum()+check-weight@ceiling) > 1e-10):
                raise ValueError("invalid accounting")
            result[window] = dict(start=start, angles=phases, sigma=sigma, gain=relative,
                                  phase=float(components[0].sum()), outside=float(components[1].sum()),
                                  power=float(components[2].sum()), per_frame=components.T.tolist())
    return result


def run(paths):
    if spread(np.zeros(10)) != 0 or spread(np.array([-.1, .1])) < .1:
        raise ValueError("spread check failed")
    data = (ROOT/"FE_F10_44.results.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != "db0daa2d870ad4269a3be2824a6925d41b66a32be761e8f7a82b18a831d3386e":
        raise ValueError("unregistered input")
    rows = [analyze(paths[2+("MDF", "NLMS").index(row["backend"])], paths[:2], row)
            for row in json.loads(data)["development"]["rows"] if row["scene"] == "weak"]
    if len(rows) != 4:
        raise ValueError("missing profile")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=4, help="direction delay MDF33 NLMS33")
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
