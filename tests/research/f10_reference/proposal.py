"""FE-F10-64: replay the proposal conditions with an offline clean intervention."""
import argparse
import json
from pathlib import Path

import numpy as np

from dynamic import inputs, packed, probe, protocol, sparse


def energy(x):
    return np.sum(x.astype(float)**2, axis=1)


def replay(parts, mic, residual):
    base, peak, parent, _ = parts["samples"].transpose(1, 0, 2)
    v = residual[:-1].astype(float)
    p = parent[1:].astype(float)
    a, b = energy(v), energy(p)
    c = (v*p).sum(1)
    gates = dict(limit=energy(peak[1:]) > energy(base[1:])*10**.03,
                 power=(a > 0) & (2*a <= energy(mic.reshape(400, 160)[:-1])),
                 angle=(c > 0) & (2*c*c >= a*b))
    mask = np.ones(399, dtype=bool)
    counts, rejected, bits = {}, {}, {}
    for name, flag in gates.items():
        counts[name] = int(flag[300:].sum())
        rejected[name] = int((mask & ~flag)[300:].sum())
        bits[name] = "".join("1" if x else "0" for x in flag[300:])
        mask &= flag
    out = parent.copy()
    gain = np.sqrt(b[mask]/a[mask])*(1-2*float(np.finfo(np.float32).eps))
    out[1:][mask] = v[mask]*gain[:, None]
    if not np.isfinite(out).all() or np.any(energy(out) > energy(base)*10**.03):
        raise ValueError("output")
    return out, np.r_[False, mask], dict(counts=counts, rejected=rejected, bits=bits,
                                        active=int(mask[300:].sum()))


def run(paths):
    source = protocol.evidence("62.results", "282e83c60919a5131ef19af533682611d2950ad917cdf41c2f9aacad16993ace")["development"]
    controls = {(r["scene"], r["case"], r["backend"], r["profile"]): r
                for r in source["rows"] if r["case"] in ("static", "moving")}
    rows, delays = [], []
    for scene in ("weak", "echo"):
        for case, mic, ref, x, lag in inputs(scene):
            if case not in ("static", "moving"):
                continue
            trace = []
            estimate = sparse(mic, ref, trace)
            k = np.array([i for i, _ in trace[289:388]])
            prior = next(d for d in source["diagnostics"] if d["case"] == case and d["scene"] == scene)
            if k.tolist() != prior["lags"]:
                raise ValueError("lag drift")
            delays.append(dict(scene=scene, case=case, truth=lag[300:399].tolist(), estimate=k.tolist()))
            for backend, exe in zip(("MDF", "NLMS"), paths):
                for profile in ("call", "assistant"):
                    parts = probe(exe, profile, packed(mic, ref))
                    base, _, _, old = parts["samples"].transpose(1, 0, 2)
                    parent = controls.pop((scene, case, backend, profile))
                    actual, mask, observed = replay(parts, mic, parts["residual"])
                    if (not np.allclose(estimate, parts["residual"], atol=1e-7, rtol=0)
                            or not np.array_equal(mask, parts["on"]) or actual.tobytes() != old.tobytes()
                            or protocol.measure(actual, x, 0, 1) != parent["candidate"]
                            or protocol.measure(base, x, 0, 1) != parent["normal"]):
                        raise ValueError("control drift")
                    clean, _, oracle = replay(parts, mic, x.reshape(400, 160))
                    metrics = protocol.measure(clean, x, 0, 1)
                    rows.append(dict(case=case, scene=scene, backend=backend, profile=profile,
                                     observed=observed, oracle=oracle, intervention=metrics,
                                     previous=parent["met"], met=protocol.compare(scene, parent["normal"], metrics)))
    if controls or len(rows) != 16:
        raise ValueError("coverage")
    return dict(delays=delays, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=2, type=Path)
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
