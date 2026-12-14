"""FE-F10-63: causal veto on the relative first-difference energy."""
import argparse
import json
from pathlib import Path

import numpy as np

from dynamic import inputs, packed, probe, protocol


def choose(parent, proposed, on):
    if (parent.shape != proposed.shape or parent.shape != (len(on), 160)
            or not np.isin(on, [0, 1]).all()
            or not np.isfinite([parent, proposed]).all()):
        raise ValueError("invalid direction")
    p, q = parent.astype(float), proposed.astype(float)
    ep, eq = (p*p).sum(1), (q*q).sum(1)
    dp, dq = (np.diff(p)**2).sum(1), (np.diff(q)**2).sum(1)
    accept = (on == 1) & (ep > 0) & (eq > 0) & (dq*ep <= 2*dp*eq)
    return np.where(accept[:, None], proposed, parent), accept


def check():
    p = np.tile(np.arange(160, dtype=float), (5, 1))
    q = -p.copy()
    q[1, ::2] *= -1
    p[2] = q[3] = 0
    flags = np.array([1, 1, 1, 1, 0])
    out, mask = choose(p, q, flags)
    if mask.tolist() != [True, False, False, False, False] or not np.array_equal(out[1:], p[1:]):
        raise ValueError("veto or bypass")
    q[0, 0] = np.nan
    try:
        choose(p, q, flags)
    except ValueError:
        return
    raise ValueError("nonfinite accepted")


def process(path, profile, mic, ref):
    parts = probe(path, profile, packed(mic, ref))
    base, _, parent, old = parts["samples"].transpose(1, 0, 2)
    out, mask = choose(parent, old, parts["on"])
    if (not np.isfinite(base).all() or
            np.any((out.astype(float)**2).sum(1) > (base.astype(float)**2).sum(1)*10**.03)
            or out[~mask].tobytes() != parent[~mask].tobytes()):
        raise ValueError("power or bypass")
    return base, parent, old, out, mask, parts["on"]


def development(paths):
    fixed = protocol.evidence("61.results", "4441fbf7470aae6d471601afcab354cd7cee62b58bfad1c5b4d0a0d11b4a5b40")
    dynamic = protocol.evidence("62.results", "282e83c60919a5131ef19af533682611d2950ad917cdf41c2f9aacad16993ace")
    result = {}
    for group, source in (("development", fixed), ("extra", fixed), ("dynamic", dynamic)):
        rows = []
        for prior in source["development" if group == "dynamic" else group]["rows"]:
            case, scene, backend, profile = (prior[k] for k in ("case", "scene", "backend", "profile"))
            path = paths[("MDF", "NLMS").index(backend)]
            if group == "dynamic":
                mic, ref, x, _ = next(z[1:] for z in inputs(scene) if z[0] == case)
            else:
                mic, ref, x = protocol.signals(scene)
                if group == "extra":
                    echo = mic-x
                    mic = {"lag37": protocol.shift(echo, 37)+x,
                           "lag240": protocol.shift(echo, 240)+x,
                           "two": echo+np.rint(protocol.shift(echo, 37)/2)+x,
                           "negative": x-echo}[case]
            base, parent, old, out, mask, flags = process(path, profile, mic, ref)
            a, b, c, d = [protocol.measure(v, x, 0, 1) for v in (base, parent, old, out)]
            if (a, b, c) != (prior["normal"], prior["parent"], prior["candidate"]):
                raise ValueError("control drift")
            if group == "development":
                m, r = mic.copy(), ref.copy()
                m[40000:], r[40000:] = 0, 0
                other = process(path, profile, m, r)[3]
                if other[:250].tobytes() != out[:250].tobytes():
                    raise ValueError("future leak")
            rows.append(dict(case=case, scene=scene, backend=backend, profile=profile,
                             offered=int(flags.sum()), accepted=int(mask.sum()),
                             late=int(mask[301:].sum()), candidate=d, seam=protocol.seam(out),
                             previous=prior["met"], met=protocol.compare(scene, a, d)))
        result[group] = rows
    if list(map(len, result.values())) != [24, 16, 56]:
        raise ValueError("coverage")
    return result


def validate(paths, roots):
    original = protocol.apply, protocol.residuals

    def apply(program, path, profile, mic, ref, unused):
        base, parent, _, out, mask, _ = process(path, profile, mic, ref)
        return base, parent, out, int(mask.sum())

    try:
        protocol.apply, protocol.residuals = apply, lambda mic, ref: None
        return protocol.validation(None, paths, *roots)
    finally:
        protocol.apply, protocol.residuals = original


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=2)
    parser.add_argument("--validation", type=Path, nargs=3)
    args = parser.parse_args()
    check()
    data = validate(args.paths, args.validation) if args.validation else development(args.paths)
    print(json.dumps(data, allow_nan=False))
