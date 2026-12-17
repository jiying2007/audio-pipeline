"""FE-F10-207. Offline ablation of isolated new substitutions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_carrier import carriers, compare, evidence, measure, outputs, pinned, replay, score
from f10_quantum_guard import eligible


def ablate(pair):
    a, b = pair
    added = b["active"] > a["active"]
    mask = eligible(a["shadow"])
    if added[0] or np.any(added[1:] & ~mask[:-1]):
        raise ValueError("misaligned pending")
    drop = added & ~np.r_[False, False, mask[:-2]]
    out = b.copy()
    out["audio"][drop, 3] = a["audio"][drop, 3]
    out["active"][drop] = a["active"][drop]
    return a, out


def inspect(pair, control, x, r):
    a, b = pair
    e = outputs(control)
    if not np.array_equal(e[1, 301:], e[2, 301:]):
        raise ValueError("echo changed")
    t = x[48000:63840].reshape(99, 160)/32768
    energy = np.sum(t*t)
    _, old, new = outputs(pair)[:, 301:]
    mix = ((new-t)**2-(old-t)**2).sum(1)/energy
    cross = (-2*e[1, 301:]*(new-old)).sum(1)/energy
    if not np.allclose(mix+cross, r["frames"], atol=1e-10, rtol=0):
        raise ValueError("component mismatch")
    if not (r["paired"][1] > 0 and r["mixed"][1] <= 0):
        return None
    j, = np.flatnonzero(r["frames"])
    i = j+301
    if not b["active"][i] > a["active"][i]:
        raise ValueError("unexplained change")
    v = a["shadow"][i-2:i]
    return dict(frame=int(i), target_rms=float(np.sqrt(np.mean(t[j]**2))*32768),
                residual_rms=np.sqrt(np.mean(v*v, axis=1)).tolist(),
                lag2=(v[:, 2:]*v[:, :-2]).sum(1).tolist(), eligible=eligible(v).tolist(),
                mixed=mix[j], cross=cross[j])


def group(paths, saved, targets):
    profile = saved["rows"][0]["profile"]
    zero = np.zeros(64000)
    control = replay(paths, profile, zero)
    filtered = ablate(control)
    pure = [measure(v, zero, 0, 1) for v in outputs(filtered)]
    safe = compare("echo", pure[0], pure[2]) and all(
        pure[2][w]["power"] <= pure[1][w]["power"] for w in ("onset", "late"))
    rows = []
    for r in saved["rows"]:
        x = r["sign"]*targets[r["case"]]
        pair = replay(paths, profile, x)
        base = score(pair, control, x)
        if any(base[k] != r[k] for k in base):
            raise ValueError("carrier drift")
        detail = inspect(pair, control, x, r)
        result = score(ablate(pair), filtered, x)
        rows.append(dict(case=r["case"], sign=r["sign"], backend=r["backend"],
                         profile=profile, detail=detail, parent=r["after"], **result))
    return dict(safe=bool(safe), rows=rows, pure=pure)


def evaluate(parent, root, san, dry_run):
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, evidence("201.results", "d98ee5bcd8df25e78da933daa306c53309db87a4c3ae37b9a1e0e54b3f638724"))
    old = evidence("206.results", "621e0cc5eaedc296140f714564eb85457dc8f424b8201881f84ea4cc83c42991")["development"]
    targets = carriers()
    if dry_run:
        return dict(groups=len(old["groups"]))
    def execute(saved):
        path = Path(saved["rows"][0]["backend"].lower()+("san" if san else ""))/"f10_stream"
        return group([parent/path, root/path], saved, targets)
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups = list(pool.map(execute, old["groups"]))
    rows = [r for g in groups for r in g["rows"]]
    if len(rows) != 40 or [i for i,r in enumerate(rows) if r["detail"]] != old["failures"]:
        raise ValueError("coverage")
    first = rows[old["failures"][0]]["detail"]
    hypothesis = (first["target_rms"] < 1 < first["residual_rms"][1]
                  and first["eligible"] == [False, True])
    regressions = [i for i, r in enumerate(rows) if max(r["mixed"]+r["paired"]) > 0
                   or ((r["before"] or r["parent"]) and not r["after"])]
    return dict(met=not regressions and all(g["safe"] for g in groups),
                hypothesis=hypothesis, regressions=regressions, groups=groups)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
