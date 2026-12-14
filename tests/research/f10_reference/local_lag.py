"""FE-F10-65: one-sample local alignment before synchronous render ingestion."""
import argparse
import json
from pathlib import Path

import numpy as np

from dynamic import inputs, packed, probe, protocol
from proposal import energy


def align(mic, ref):
    if (mic.shape != ref.shape or mic.ndim != 1 or len(mic) % 160
            or not np.isfinite([mic, ref]).all()):
        raise ValueError("invalid pair")
    history = np.pad(ref.astype(float), (319, 0))
    out, track, lag = np.empty_like(ref), [], 0
    for i in range(0, len(mic), 160):
        x = mic[i:i+160].astype(float)
        best, score = lag, 0.
        for k in (lag, lag-1, lag+1):
            if 0 <= k <= 319:
                v = history[i+319-k:i+479-k]
                power = v@v
                explained = (x@v)**2/power if power else 0.
                if explained > score:
                    best, score = k, explained
        if 2*score >= x@x:
            lag = best
        track.append(lag)
        out[i:i+160] = history[i+319-lag:i+479-lag]
    return out, np.array(track)


def check():
    ref = np.random.RandomState(65).randint(-3000, 3000, 800)
    lag = np.array([0, 1, 2, 1, 0])
    mic = -ref[np.arange(800)-np.repeat(lag, 160)]
    y, k = align(mic, ref)
    if not np.array_equal(y, -mic) or not np.array_equal(k, lag):
        raise ValueError("polarity or reversal")
    if align(np.zeros_like(ref), ref)[1].any() or align(ref, np.zeros_like(ref))[0].any():
        raise ValueError("silence")
    if not np.array_equal(y[:480], align(mic[:480], ref[:480])[0]):
        raise ValueError("prefix")


def signals(group, scene, case):
    if group == "dynamic":
        return next(z[1:] for z in inputs(scene) if z[0] == case)
    m, r, x = protocol.signals(scene)
    echo = m-x
    if group == "extra":
        m = {"lag37": protocol.shift(echo, 37)+x,
             "lag240": protocol.shift(echo, 240)+x,
             "two": echo+np.rint(protocol.shift(echo, 37)/2)+x,
             "negative": x-echo}[case]
    return m, r, x, None


def compare(path, profile, mic, ref, aligned):
    orig = probe(path, profile, packed(mic, ref))
    trial = orig if np.array_equal(ref, aligned) else probe(path, profile, packed(mic, aligned))
    base, _, parent, old = orig["samples"].transpose(1, 0, 2)
    normal, _, _, out = trial["samples"].transpose(1, 0, 2)
    if not np.isfinite(trial["samples"]).all() or np.any(energy(out) > energy(normal)*10**.03):
        raise ValueError("internal ceiling")
    excess = np.flatnonzero(energy(out) > energy(base)*10**.03)
    return base, parent, old, out, int(trial["on"].sum()), excess.tolist()


def run(paths):
    fixed = protocol.evidence("61.results", "4441fbf7470aae6d471601afcab354cd7cee62b58bfad1c5b4d0a0d11b4a5b40")
    dynamic = protocol.evidence("62.results", "282e83c60919a5131ef19af533682611d2950ad917cdf41c2f9aacad16993ace")
    result = {}
    for group, source in (("development", fixed["development"]), ("extra", fixed["extra"]),
                          ("dynamic", dynamic["development"])):
        rows = []
        for prior in source["rows"]:
            case, scene, backend, profile = (prior[k] for k in ("case", "scene", "backend", "profile"))
            path = paths[("MDF", "NLMS").index(backend)]
            mic, ref, x, truth = signals(group, scene, case)
            aligned, track = align(mic, ref)
            if not np.array_equal(aligned[:40000], align(mic[:40000], ref[:40000])[0]):
                raise ValueError("future reference")
            base, _, old, out, n, excess = compare(path, profile, mic, ref, aligned)
            a, b, c = [protocol.measure(v, x, 0, 1) for v in (base, old, out)]
            if a != prior["normal"] or b != prior["candidate"]:
                raise ValueError("control drift")
            rows.append(dict(case=case, scene=scene, profile=profile, backend=backend,
                             moves=int(np.count_nonzero(np.diff(np.r_[0, track]))),
                             wrong=None if truth is None else int(np.sum(track != truth)),
                             frames=n, excess=excess, candidate=c, previous=prior["met"],
                             met=protocol.compare(scene, a, c)))
        result[group] = rows
    if list(map(len, result.values())) != [24, 16, 56]:
        raise ValueError("coverage")
    return result


def validate(paths, roots):
    original = protocol.apply, protocol.residuals
    audit = []

    def apply(program, path, profile, mic, ref, aligned):
        base, parent, _, out, n, excess = compare(path, profile, mic, ref, aligned)
        audit.append(dict(changed=not np.array_equal(ref, aligned), excess=excess))
        return base, parent, out, n

    try:
        protocol.apply, protocol.residuals = apply, lambda m, r: align(m, r)[0]
        result = protocol.validation(None, paths, *roots)
        result["audit"] = audit
        return result
    finally:
        protocol.apply, protocol.residuals = original


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=2, type=Path)
    parser.add_argument("--validation", nargs=3, type=Path)
    args = parser.parse_args()
    check()
    data = validate(args.paths, args.validation) if args.validation else run(args.paths)
    print(json.dumps(data, allow_nan=False))
