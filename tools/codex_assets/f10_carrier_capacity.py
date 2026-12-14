"""FE-F10-259. Projection headroom of direction-only weak-near replacements."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_carrier import carriers, evidence, pinned, replay, score
from f10_fraction_guard import decode, eligible, signals


def analyze(pair, target):
    old, current = pair
    echo, ref, _ = signals("jump")
    bits, full = decode(old, echo+target, ref)
    once = np.r_[False, eligible(old["shadow"][:-1])]
    twice = once & np.r_[False, once[:-1]]
    added = (bits == 8) & twice
    normal, base = old["audio"][:, 0], old["audio"][:, 3]
    blend = ((29*base.astype(float)+3*full.astype(float))/32).astype("=f4")
    prediction = np.where(added[:, None], blend, base)
    if (prediction.tobytes() != current["audio"][:, 3].tobytes()
            or not np.array_equal(current["active"], (bits == 0) | added)):
        raise ValueError("observer disagreement")
    if not target.any():
        return None
    x = target[48000:63840].reshape(99, 160)/32768
    energy = np.sum(x*x)
    start = np.sum((base[301:].astype(float)-normal[301:])*x)/energy
    actual = np.sum((prediction[301:].astype(float)-normal[301:])*x)/energy
    layers = {}
    for name, endpoint in (("fraction", blend), ("full", full)):
        delta = (endpoint[301:].astype(float)-base[301:])*x/energy
        frame = delta.sum(axis=1)
        positive = np.maximum(delta, 0).sum(axis=1)
        levels = []
        for mask in (twice, once, np.ones_like(once)):
            keep = ((bits == 8) & mask)[301:]
            shared = start+np.maximum(frame[keep], 0).sum()
            upper = start+positive[keep].sum()
            if upper+1e-12 < shared or (levels and upper+1e-12 < levels[-1]["upper"]):
                raise ValueError("bound drift")
            levels.append(dict(count=int(keep.sum()), shared=shared, upper=upper))
        layers[name] = levels
    if actual > layers["fraction"][0]["upper"]+1e-12:
        raise ValueError("actual exceeds bound")
    return dict(start=start, actual=actual, layers=layers,
                frames=[[int(j), int(bits[j]), bool(once[j]), bool(twice[j]),
                         frame[j-301], positive[j-301]] for j in range(301, 400)])


def evaluate(parent, candidate, san, dry_run):
    old = evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac")
    saved = evidence("208.results", "25f315ff95a0e0009eed7b7f165a078670960ab67cc986d2e33b8b03152ad15e")
    pinned(parent, san, old)
    pinned(candidate, san, saved)
    if dry_run:
        return dict(views=40, controls=4)
    targets = carriers()
    failures = []
    total = 0
    for group in saved["development"]["groups"]:
        profile, backend = group["profile"], group["backend"]
        path = Path(backend.lower()+("san" if san else ""))/"f10_stream"
        paths = [parent/path, candidate/path]
        zero = np.zeros(64000)
        control = replay(paths, profile, zero)
        analyze(control, zero)
        for row in group["rows"]:
            target = row["sign"]*targets[row["case"]]
            pair = replay(paths, profile, target)
            scored = score(pair, control, target)
            if any(scored[k] != row[k] for k in ("before", "after", "mixed", "paired")):
                raise ValueError("score drift")
            detail = analyze(pair, target)
            total += 1
            if not scored["after"]:
                failures.append(dict(backend=backend, profile=profile, case=row["case"],
                                     sign=row["sign"], **detail))
    if total != 40 or len(failures) != 8:
        raise ValueError("coverage")
    counts = {arm: [sum(int(r["layers"][arm][j]["upper"] < .03) for r in failures)
                    for j in range(3)] for arm in ("fraction", "full")}
    return dict(met=counts["fraction"][1] > 0, excluded=counts, rows=failures)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
