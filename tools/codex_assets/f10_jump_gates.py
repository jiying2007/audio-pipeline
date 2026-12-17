"""FE-F10-192. Decode the delayed replacement gates and ablate direction offline."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_jump_components import compare, evidence, measure, packed, pinned, run, signals, wave
from f10_jump_trace import match, THRESHOLD


def dot(x, y):
    return np.cumsum(x*y, axis=1)[:, -1]


def decode(y, mic, ref):
    normal, peak, prior, original = y["audio"].astype(float).transpose(1, 0, 2)
    v = np.zeros_like(prior)
    v[1:] = y["shadow"][:-1]
    m = np.zeros_like(v)
    m[1:] = mic.reshape(-1, 160)[:-1]
    a, b, c = dot(v, v), dot(prior, prior), dot(v, prior)
    cap = dot(normal, normal)*10**.03
    bits = (1*(a <= 0) + 2*(2*a > dot(m, m)) + 4*(c <= 0) + 8*(2*c*c < a*b))
    if not np.array_equal(bits == 0, y["active"]):
        raise ValueError("activation drift")
    out = prior.astype(np.float32)
    limited = dot(peak, peak) > cap
    for i in np.flatnonzero((bits & 7) == 0):
        preserve = limited[i] or match(v[i], ref, int(i))[1] > THRESHOLD
        gain = np.sqrt((b[i] if preserve else cap[i])/a[i])*(1-2*np.finfo(np.float32).eps)
        out[i] = v[i]*gain
    fixed = bits != 8
    if out[fixed].tobytes() != original[fixed].astype(np.float32).tobytes():
        raise ValueError("reconstruction drift")
    if not np.isfinite(out).all() or np.any(dot(out.astype(float), out.astype(float)) > cap):
        raise ValueError("power cap")
    return bits, out


def evaluate(root, san, dry_run):
    pinned(root, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    dev = evidence("158.results", "36c23653da7ca3c4302ac90e3a8ad21f96841a0e4510b7d6ed0e34536389c746")["development"]["rows"]
    pairs = evidence("191.results", "534181d04b50843e91c915c501063003196348d50e937ee56a8299dfefe0dad2")["development"]["rows"]
    if len(dev) != 40 or len(pairs) != 4:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(dev)+2*len(pairs))
    rows, stats = [], []

    def replay(r, scene, mic, ref, target, sign):
        backend, profile = r["backend"], r["profile"]
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        y = run(exe, profile, packed(mic, ref))
        bits, out = decode(y, mic, ref)
        normal, old, new = [measure(v, target, 0, 1) for v in
                            (y["audio"][:, 0], y["audio"][:, 3], out)]
        if not sign and old != r["out"]:
            raise ValueError("historical score")
        rows.append(dict(backend=backend, profile=profile, scene=scene, sign=sign,
                         hz=3376 if sign else r["hz"], before=compare(scene, normal, old),
                         after=compare(scene, normal, new), normal=normal, old=old, new=new,
                         mask="".join(format(i, "x") for i in bits)))
        return bits[301:]

    for r in dev:
        args = wave(r["hz"]) if r["hz"] else signals(r["scene"])
        replay(r, r["scene"], *args, 0)
    mic, ref, _ = signals("jump")
    x = wave(3376)[2]
    for r in pairs:
        p, n = [replay(r, "weak", mic+s*x, ref, s*x, s) for s in (1, -1)]
        state = 2*(p == 0)+(n == 0)
        if not np.array_equal(state, np.array(r["frames"])[:, 0]):
            raise ValueError("polarity drift")
        reasons = np.bincount(p[state == 1], minlength=16)
        stats.append(dict(backend=r["backend"], profile=r["profile"], reasons=reasons.tolist(),
                          majority=bool(2*reasons[8] > reasons.sum())))
    regressions = [i for i, r in enumerate(rows) if r["before"] and not r["after"]]
    restored = sum(r["after"] and not r["before"] and r["backend"]=="MDF" and r["sign"]==1
                   for r in rows)
    return dict(met=restored == 2 and not regressions, restored=restored, regressions=regressions,
                hypothesis=all(r["majority"] for r in stats if r["backend"]=="MDF"),
                stats=stats, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
