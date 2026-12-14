"""FE-F10-152. Development-only upper bounds on weak near-end projection."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_gap_voice import assess, compare, evidence, measure, packed, run, signals


def bounds(x, normal, current, free):
    # Fixed frames consume part of the total squared error budget.
    energy = np.sum(x*x)
    if energy <= 0:
        raise ValueError("zero target")
    base = np.sum(x*normal)
    fixed = np.sum(x[~free]*current[~free])
    budget = np.sum((normal-x)**2) - np.sum((current[~free]-x[~free])**2)
    t = np.linalg.norm(x[free], axis=1)
    cap = np.linalg.norm(normal[free], axis=1)*10**.015
    cap[t == 0] = 0
    def delta(z):
        return (fixed + t@z - base)/energy
    def cost(z):
        return np.sum((z-t)**2)
    closest = np.minimum(t, cap)
    if cost(closest) > budget:
        return delta(cap), None
    if cost(cap) <= budget:
        return delta(cap), delta(cap)
    # For a common multiplier the optimal amplitudes are min(cap, k*t).
    low, high = 1., max(cap[t > 0]/t[t > 0])
    for _ in range(80):
        mid = (low+high)/2
        if cost(np.minimum(mid*t, cap)) <= budget:
            low = mid
        else:
            high = mid
    a, b = delta(np.minimum(low*t, cap)), delta(np.minimum(high*t, cap))
    if b-a > 1e-10:
        raise ValueError("unresolved interval")
    return delta(cap), b


def check():
    x = np.array([[1., 0], [0, 0]])
    free = np.ones(2, dtype=bool)
    if abs(bounds(x, x, x, free)[1]) > 1e-10:
        raise ValueError("zero error budget")
    if bounds(x, x, -x, ~free)[1] is not None:
        raise ValueError("infeasible fixed output")
    if abs(bounds(x, -x, x, free)[1] - (1 + 10**.015)) > 1e-10:
        raise ValueError("opposite")
    try:
        bounds(x*0, x, x, free)
    except ValueError:
        return
    raise ValueError("zero target accepted")


def wave(hz):
    mic, ref, _ = signals("echo")
    t = np.arange(64000)/16000
    x = np.rint(750*np.sin(2*np.pi*(hz*t + 13*t**2)))
    x[:32000] = 0
    if hz == 211 and not np.array_equal(x, signals("weak")[2]):
        raise ValueError("chirp drift")
    return mic+x, ref, x


def inspect(y, x):
    frames = y["audio"].astype(float)[301:]
    normal, peak, prior, out = frames.transpose(1, 0, 2)
    target = x[48000:63840].reshape(99, 160)/32768
    limited = (peak**2).sum(1) > (normal**2).sum(1)*10**.03
    active = y["active"][301:].astype(bool)
    if np.any(active & ~limited) or not np.array_equal(prior[~active], out[~active]):
        raise ValueError("replacement mismatch")
    power, joint = bounds(target, normal, prior, np.ones(99, dtype=bool))
    _, gated = bounds(target, normal, prior, limited)
    actual = np.sum((out-normal)*target)/np.sum(target**2)
    if joint is None or joint > power+1e-10 or (gated is not None and gated > joint+1e-10):
        raise ValueError("bound order")
    if np.sum((out-target)**2) <= np.sum((normal-target)**2):
        if gated is None or actual > gated+1e-10:
            raise ValueError("actual above bound")
    return dict(power=power, joint=joint, gated=gated, actual=actual,
                limited=np.flatnonzero(limited).tolist(), active=np.flatnonzero(active).tolist())


def evaluate(root, san, dry):
    check()
    assess(root, san, True)
    controls = evidence("138.results", "89742b3622a6bd8bf5a20a6169f3cb595b3b0ae9ed04f34de00294baa37f3a68")
    if dry:
        return dict(views=24)
    rows = []
    for r in controls["development"]["rows"]:
        if r["frames"]:
            continue
        backend, profile = r["backend"], r["profile"]
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        for hz in (0, 211, 422, 844, 1688, 3376):
            scene = "weak" if hz else "echo"
            mic, ref, x = wave(hz) if hz else signals(scene)
            y = run(exe, profile, packed(mic, ref))
            normal, out = [measure(y["audio"][:, i], x, 0, 1) for i in (0, 3)]
            if hz in (0, 211) and (normal != r[scene]["normal"] or out != r[scene]["candidate"]):
                raise ValueError("138 drift")
            rows.append(dict(backend=backend, profile=profile, hz=hz, normal=normal, out=out,
                             met=compare(scene, normal, out), late=inspect(y, x) if hz else None))
    return dict(met=len(rows) == 24 and all(r["met"] for r in rows), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.root, args.san, args.dry_run), allow_nan=False))
