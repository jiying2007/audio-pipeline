"""FE-F10-44-B. Diagnostic only. No clean component enters a candidate."""
import argparse
import json
from pathlib import Path

import numpy as np

from phase_budget import candidate, fixed, limit, plane


def bound(path, program, profile):
    data, normal, x = fixed(path/"reference", profile, "weak")
    peak = candidate(path, data)[0][:, :160]
    y = limit(program, normal, peak)[0][301:].astype(float)
    base = normal[301:].astype(float)
    p = peak[301:].astype(float)
    power = np.sum(base**2, axis=1)*10**.03
    mask = np.sum(p*p, axis=1) > power
    if not np.array_equal(y[~mask], p[~mask]):
        raise ValueError("non-binding frames changed")
    target = x[300*160:399*160].reshape(-1, 160)
    norm = np.linalg.norm(target, axis=1)
    energy = np.sum(target**2)
    if np.any(norm == 0) or not mask.any():
        raise ValueError("degenerate control")
    t = np.arange(300*160, 399*160)/16000
    q = np.cos(2*np.pi*(211*t+13*t*t)).reshape(-1, 160)
    partial = plane(target[mask], q[mask], y[mask])
    fixed_part = np.sum(p[~mask]*target[~mask])/energy
    base_proj = np.sum(base*target)/energy
    ratio = np.sum(target[mask]**2)/energy
    theoretical = fixed_part+norm[mask]@np.sqrt(power[mask])/energy
    witness = p.copy()
    witness[mask] = target[mask]*(np.sqrt(power[mask])/norm[mask])[:, None]
    if abs(np.sum(witness*target)/energy-theoretical) > 1e-10:
        raise ValueError("bound not attained")
    return dict(profile=profile, active=int(mask.sum()), bypass=int((~mask).sum()),
                measured=np.sum(y*target)/energy-base_proj,
                rotated=fixed_part+ratio*partial["rotated"]-base_proj,
                aligned=fixed_part+ratio*partial["aligned"]-base_proj,
                ceiling=theoretical-base_proj)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", type=Path, nargs=2)
    args = parser.parse_args()
    rows = [dict(backend=b, **bound(path, args.program, profile))
            for b, path in zip(("MDF", "NLMS"), args.paths) for profile in ("call", "assistant")]
    print(json.dumps(dict(rows=rows), allow_nan=False))
