"""FE-F10-164. Retest the locked high-band change on original comparison sets."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

import numpy as np

from f10_motion_timing import evidence


def check(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("identity: " + path.name)


def scores(d):
    out = {}
    for name in ("single", "adjacent"):
        group = d[name]
        out[name+"_voice"] = [r["delta"][1] for r in group["rows"]]
        out[name+"_drop"] = [r["drop"][1] for r in group["drops"]]
    adjacent = d["adjacent"]["rows"]
    if any(("after" in r) != (r["start"] == 4) for r in adjacent):
        raise ValueError("unexpected adjacent window")
    out["adjacent_after"] = [r["after"][1] for r in adjacent if r["start"] == 4]
    out["triple_voice"] = [r["delta"] for r in d["triple"]["rows"]]
    out["triple_after"] = [r["after"] for r in d["triple"]["rows"]]
    out["triple_pure"] = [v for r in d["triple"]["pure"] for v in r["drop"]]
    arms = [a for r in d["bursts"]["rows"] for a in r["arms"]]
    out["bursts_voice"] = [r["delta"] for r in arms]
    for key in ("gap", "end"):
        out["bursts_"+key] = [r[key] for r in arms]
        out["control_"+key] = [r[key] for r in d["bursts"]["controls"]]
    return out


def report(old, new):
    counts = {}
    for key, before in old.items():
        a, b = np.asarray(before), np.asarray(new[key])
        if a.shape != b.shape or not np.isfinite(b).all():
            raise ValueError(key)
        threshold = -.3 if key.endswith("_voice") else 3.
        x, y = a >= threshold, b >= threshold
        counts[key] = dict(size=len(a), before=x.sum(0).tolist(), after=y.sum(0).tolist(),
                           gained=(y & ~x).sum(0).tolist(), lost=(x & ~y).sum(0).tolist(),
                           worst=(b-a).min(0).tolist())
    return dict(met=not any(np.any(r["lost"]) for r in counts.values()), counts=counts, scores=new)


def phase_scores(data):
    arms = [r["scores"][1] for r in data["rows"]]
    return dict(phase_voice=[s["delta"] for s in arms], gap=[s["gap"] for s in arms],
                end=[s["end"] for s in arms])


def evaluate(base, control, anchor, candidate, phase, san, dry_run):
    previous = evidence("126.results", "e7ef76c4eb4a7ac28607d1d98ba0a0850fa437c2acdd989b7ec395df7ec940ea")
    timing = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")
    locked = evidence("163.results", "3359d009a3ab3c9902b2237f324e9ee50ffae2414fb765916197edd404629ed2")
    for record, exe in ((timing, anchor), (locked, candidate)):
        hashes = {Path(p).name: h for h, p in (s.split() for s in record["binary_sha256"].splitlines())}
        for path in (exe, Path(str(exe)+"san")):
            check(path, hashes[path.name])
    check(control, "64a8d14cad2d7cc83c09cec74bcb7d3674772981659a48bc163a95fd823dbfd5")
    check(base/"phase.py", "fda0dcedcae3ab456d4a87f3eb89cf4cb5ea7dde88b0de90c1e32a8b25926c8f")
    check(base/"retest.py", "1882d473582cee930170aca9521335958c1d9877a854ce366d7fb08d23ab0db7")
    if dry_run:
        return dict(views=136 if phase else 460)
    if phase:
        if san:
            raise ValueError("phase always checks both builds")
        result = runpy.run_path(str(base/"phase.py"))["assess"](
            [anchor, Path(str(anchor)+"san"), candidate, Path(str(candidate)+"san")])
        if [r["sha256"] for r in result["rows"]] != [r["sha256"] for r in previous["timing"]["rows"]]:
            raise ValueError("phase inputs")
        return report(phase_scores(previous["timing"]), phase_scores(result))
    result = runpy.run_path(str(base/"retest.py"))["run"](
        control, Path(str(candidate)+"san") if san else candidate)
    baseline = previous["development"]
    if [v["restored"] for v in result["records"]] != [v["restored"] for v in baseline["records"]]:
        raise ValueError("decision drift")
    return dict(report(scores(baseline), scores(result)), outputs=[v["output"] for v in result["records"]])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "control", "anchor", "candidate"):
        cli.add_argument(name, type=Path)
    for name in ("--phase", "--san", "--dry-run"):
        cli.add_argument(name, action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
