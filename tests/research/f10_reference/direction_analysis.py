"""FE-F10-39. Replay the frozen parent, test the new direction and retain failures."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from power_analysis import ROOT, limit, run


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
    result, count = limit(program, base, peak)
    b, p = base.astype(float), peak.astype(float)
    maximum = np.sum(b*b, axis=1)*10**.03
    energy = np.sum(p*p, axis=1)
    active = energy > maximum
    d = p[active]-b[active]
    vector = d+(maximum[active]/energy[active])[:, None]*b[active]
    scale = np.sqrt(maximum[active]/np.sum(vector*vector, axis=1))
    expected = vector*scale[:, None]*(1-2*np.finfo(np.float32).eps)
    error = np.linalg.norm(result[active].astype(float)-expected, axis=1)
    relative = np.max(error/np.maximum(np.sqrt(maximum[active]), 1e-38))
    if not np.isfinite(relative) or relative > 1e-6:
        raise ValueError("direction mismatch")
    return dict(active=count, max_relative_error=relative)


def verify(program, parent, paths):
    raw = (ROOT/"FE_F10_38.results.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "bd22e2aaf57240a2292a5b0086ecf476a7002d0a5b1d3fdc6d6813ba835227b2":
        raise ValueError("unregistered parent")
    reference = json.loads(raw)["development"]
    if run(parent, paths) != reference:
        raise ValueError("parent reproduction failed")
    vectors = check_vectors(program)
    current = run(program, paths)
    for old, new in zip(reference["rows"], current["rows"]):
        if any(old[k] != new[k] for k in ("backend", "profile", "scene", "normal", "limited_frames")):
            raise ValueError("changed input or intervention schedule")
    return dict(**current, vectors=vectors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("parent", type=Path)
    parser.add_argument("paths", nargs=2, type=Path, help="MDF33 NLMS33")
    args = parser.parse_args()
    print(json.dumps(verify(args.program, args.parent, args.paths), allow_nan=False))
