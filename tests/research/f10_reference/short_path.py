"""FE-F10-51. A shadow delayed scalar fit using past PCM only."""
import argparse
import json
from pathlib import Path

import numpy as np

from array_motion import evidence
from array_transfer import windows
from freeze import probe, signals
from injection import sources
from phase_smooth import candidate, compare, limit, measure, seam, stress
from phase_transfer import clips


def residuals(mic, ref):
    m, r = (np.asarray(x, dtype=float) for x in (mic, ref))
    if any(x.shape != (64000,) or not np.isfinite(x).all() or
           np.max(abs(x)) > 32768 for x in (m, r)):
        raise ValueError("invalid PCM")
    y = m.copy()
    for i in range(1760, len(m), 160):
        history = r[i-1759:i]
        cross = np.correlate(history, m[i-1600:i], "valid")[::-1]
        sums = np.r_[0., np.cumsum(history**2)]
        power = (sums[1600:] - sums[:-1600])[::-1]
        gains = np.divide(cross, power, out=np.zeros(160), where=power > 0)
        lag = np.argmax(cross*gains)
        y[i:i+160] -= gains[lag]*r[i-lag:i+160-lag]
    return y.reshape(400, 160)


def apply(program, path, profile, mic, ref, residual):
    pcm = np.column_stack([x.reshape(400, 160) for x in (mic, ref)]).astype(np.int16)
    frames = probe(path/"reference/f10_fixed", profile, pcm.tobytes(), 483)
    normal = frames[:, 323:]
    peak = candidate(path, frames[:, :323].tobytes())[0][:, :160]
    parent, _ = limit(program, normal, peak)
    out = parent.copy()
    ceiling = (normal.astype(float)**2).sum(axis=1)*10**.03
    active = (peak.astype(float)**2).sum(axis=1) > ceiling
    changed = 0
    for j in np.flatnonzero(active):
        if j == 0:
            continue
        v = residual[j-1]
        m = mic[(j-1)*160:j*160].astype(float)
        w = parent[j].astype(float)
        a, b, c = v@v, w@w, v@w
        if 0 < 2*a <= m@m and c > 0 and 2*c*c >= a*b:
            out[j] = v*np.sqrt(b/a)*(1-2*np.finfo(np.float32).eps)
            changed += 1
    if (not np.isfinite(out).all() or np.any((out.astype(float)**2).sum(axis=1) > ceiling)
            or out[~active].tobytes() != parent[~active].tobytes()):
        raise ValueError("output contract")
    return normal, parent, out, changed


def shift(x, delay):
    return np.pad(x, (delay, 0))[:len(x)]


def check(program):
    stress(program)
    r = np.random.RandomState(510).randint(-2000, 2000, 64000)
    for delay in (0, 37, 159):
        if residuals(-shift(r, delay), r)[11:].any():
            raise ValueError("delay or sign")
    z = np.zeros_like(r, dtype=float)
    if residuals(r, z).ravel().tolist() != r.tolist():
        raise ValueError("silent reference")
    z[0] = np.nan
    try:
        residuals(z, r)
    except ValueError:
        return
    raise ValueError("accepted nonfinite")


def development(program, paths, extra):
    check(program)
    rows = []
    for rec in parent44()["development"]["rows"]:
        backend, profile, scene = (rec[k] for k in ("backend", "profile", "scene"))
        path = paths[("MDF", "NLMS").index(backend)]
        mic, ref, x = signals(scene)
        if extra and scene != "weak":
            continue
        cases = {"original": mic}
        if extra:
            echo = mic-x
            cases = {"lag37": shift(echo, 37)+x, "lag240": shift(echo, 240)+x,
                     "two": echo+np.rint(shift(echo, 37)/2)+x, "negative": x-echo}
        for case, m in cases.items():
            y = residuals(m, ref)
            base, parent, out, count = apply(program, path, profile, m, ref, y)
            a, b, c = [measure(v, x, 0, 1) for v in (base, parent, out)]
            if not extra:
                if a != rec["normal"] or b != rec["candidate"]:
                    raise ValueError("parent drift")
                mm, rr = m.copy(), ref.copy()
                mm[40000:], rr[40000:] = 0, 0
                other = apply(program, path, profile, mm, rr, residuals(mm, rr))[2]
                if other[:250].tobytes() != out[:250].tobytes():
                    raise ValueError("future leak")
            rows.append(dict(backend=backend, profile=profile, scene=scene, case=case,
                             frames=count, normal=a, parent=b, candidate=c,
                             seam=seam(out), parent_seam=seam(parent), met=compare(scene, a, c)))
    return dict(rows=rows, met=len(rows) == (16 if extra else 24) and all(r["met"] for r in rows))


def parent44():
    return evidence("44.results", "db0daa2d870ad4269a3be2824a6925d41b66a32be761e8f7a82b18a831d3386e")


def validation(program, paths, ami, p808, arrays):
    lock = evidence("45_INPUTS", "a7c18f71234f9f871f99cd49f2db816d572f693234ea6243ef3228a2babe9fbf")
    prev = evidence("45.results", "662557faa36901da11caccfbbcc417582d1544180f24ad04d2a7d20602e498ca")
    def key(r):
        return (r["clip"], r["peak"], r["backend"], r["profile"])

    controls = {key(r): r["deltas"]["delay"] for r in prev["evaluation"]["rows"]}
    controls.update({key(r): [r["projection_delta"], r["error_delta"]]
                     for r in parent44()["evaluation"]["rows"]})
    items = [("P808", name, x) for name, x in sources(p808)]
    items.extend(("AMI", d["sha256"], x) for d, x in clips(ami))
    items.extend(("array", d["sha256"], x[:, 0]) for d, x in windows(ami, arrays, lock["audio"])
                 if x is not None)
    rows = []
    for corpus, code, clip in items:
        for amp in (750, 3000):
            near = np.rint(amp*clip)
            x = near[:-160]/32768
            mic, ref, _ = signals("echo")
            mic += np.pad(near, (32000, 0))
            y = residuals(mic, ref)

            def score(out):
                v = out[201:].astype(float).ravel()
                return np.array([np.sum(x*v), np.sum((x-v)**2)])/np.sum(x*x)

            for path, backend in zip(paths, ("MDF", "NLMS")):
                for profile in ("call", "assistant"):
                    base, parent, out, count = apply(program, path, profile, mic, ref, y)
                    prior = controls.pop((code, amp, backend, profile))
                    if max(abs(score(parent)-score(base)-prior)) > 1e-10:
                        raise ValueError("control drift")
                    rows.append(dict(corpus=corpus, clip=code, peak=amp, backend=backend,
                                     profile=profile, frames=count, parent=prior,
                                     delta=(score(out)-score(base)).tolist()))
    if controls or len(rows) != 176:
        raise ValueError("validation coverage")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", type=Path, nargs=2)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--extra", action="store_true")
    mode.add_argument("--validation", type=Path, nargs=3)
    args = parser.parse_args()
    result = (validation(args.program, args.paths, *args.validation) if args.validation
              else development(args.program, args.paths, args.extra))
    print(json.dumps(result, allow_nan=False))
