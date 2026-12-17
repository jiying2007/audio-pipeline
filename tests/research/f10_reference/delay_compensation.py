"""FE-F10-44. Replay the frozen parent, test the new direction and retain failures."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from power_analysis import ROOT, candidate, fixed, limit, run


def check_vectors(program):
    rng = np.random.RandomState(1212)
    base = rng.randn(400, 160).astype(np.float32)
    peak = 2*rng.randn(400, 160).astype(np.float32)
    base[:2] = 0
    peak[0] = 0
    peak[2] = base[2]
    peak[3] = -base[3]*2
    base[4:6] = 0
    base[4, 0], base[5, 0] = np.finfo(np.float32).tiny, 1e30
    peak[4:6] = 0
    peak[4, 1], peak[5, 1] = np.finfo(np.float32).max, -1e35
    # Keep the extreme impulse on a non-wrapping position.
    peak[4:6, 80] = peak[4:6, 1]
    peak[4:6, 1] = 0
    result, count = limit(program, base, peak)
    b, p = base.astype(float), peak.astype(float)
    maximum = np.sum(b*b, axis=1)*10**.03
    energy = np.sum(p*p, axis=1)
    active = energy > maximum
    d = p[active]-b[active]
    vector = d+(maximum[active]/energy[active])[:, None]*b[active]
    scale = np.sqrt(maximum[active]/np.sum(vector*vector, axis=1))
    full = p.copy()
    full[active] = vector
    indices = np.arange(160)
    omega = 2*np.pi*np.fft.rfftfreq(160)
    z = np.exp(-1j*omega)
    h = (1-z)/(1-np.exp(-2*np.pi*80/16000)*z)
    shifted = []
    for i in np.flatnonzero(active):
        spec = abs(np.fft.rfft(full[i]))**2
        k = 1
        for j in range(2, 80):
            if spec[j] > spec[k]*(1+1e-11):
                k = j
        delay = np.angle(h[k])/omega[k]
        prior = full[i-1] if i else np.zeros(160)
        shifted.append(np.interp(indices-delay, np.arange(-160, 160), np.r_[prior, full[i]]))
    vector = np.array(shifted)
    norm = np.sum(vector*vector, axis=1)
    scale = np.sqrt(np.divide(maximum[active], norm, out=np.zeros_like(norm), where=norm > 0))
    expected = vector*scale[:, None]*(1-2*np.finfo(np.float32).eps)
    error = np.linalg.norm(result[active].astype(float)-expected, axis=1)
    relative = np.max(error/np.maximum(np.sqrt(maximum[active]), 1e-38))
    if not np.isfinite(relative) or relative > 1e-6:
        raise ValueError("direction mismatch")
    return dict(active=count, max_relative_error=relative)


def verify(program, parent, paths):
    raw = (ROOT/"FE_F10_39.results.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "f771d3e911204b43d2c6970807707ead943bc5557afb11cb0ea0a53d5888f551":
        raise ValueError("unregistered parent")
    reference = json.loads(raw)["development"]
    if run(parent, paths)["rows"] != reference["rows"]:
        raise ValueError("parent reproduction failed")
    vectors = check_vectors(program)
    current = run(program, paths)
    for old, new in zip(reference["rows"], current["rows"]):
        if any(old[k] != new[k] for k in ("backend", "profile", "scene", "normal", "limited_frames")):
            raise ValueError("changed input or intervention schedule")
        path = paths[("MDF", "NLMS").index(new["backend"])]
        data, normal, _ = fixed(path/"reference", new["profile"], new["scene"])
        protected = candidate(path, data)[0][:, :160]
        ratios = {}
        for name, exe in (("parent", parent), ("delay", program)):
            y = limit(exe, normal, protected)[0][201:].astype(float)
            inside = np.mean(np.diff(y, axis=1)**2)
            if not inside:
                raise ValueError("no within-frame variation")
            ratios[name] = np.mean((y[1:, 0]-y[:-1, -1])**2)/inside
        new["boundary_ratio"] = ratios
    return dict(**current, vectors=vectors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("parent", type=Path)
    parser.add_argument("paths", nargs=2, type=Path, help="MDF33 NLMS33")
    args = parser.parse_args()
    print(json.dumps(verify(args.program, args.parent, args.paths), allow_nan=False))
