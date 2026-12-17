"""FE-F10-223. Evaluate a frame-local output projection against frozen gap arms."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"tests/research/f10_reference"))
from period_gap import REFERENCE, evaluate


def rows(n, sha):
    data = REFERENCE.with_name(f"FE_F10_{n}.results.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("evidence drift")
    result = json.loads(data)["development"]["rows"]
    if len(result) != 80:
        raise ValueError("coverage")
    return result


def compare(parent, probe, sanitized, dry_run):
    base = rows(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea")
    prior = rows(187, "46f7cc0873d99230b74bf3622df6e92774789e92178d39040d7014d64b1511ef")
    expected = ["c5baa3baa22111011c6f330e601c7c60d6fac88998701dd3e94668c518245d67","f57019a1dab56c8338c4743d928d004cdf4583caffd32a5d0d3d612e538b81cd","0c166caf4b0f34fcd45f723fc767c705f01c0d841ac136fc0074e5ba32e31f4f"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in (parent, probe, sanitized)] != expected:
        raise ValueError("binary drift")
    if dry_run:
        return dict(views=len(base))
    result = evaluate(parent, probe, sanitized)
    accepted = True
    summary = {}
    for label in ("single", "double"):
        deltas, losses = [], []
        for i, (a, b, v) in enumerate(zip(base, prior, result["rows"])):
            if any(a[k] != b[k] or a[k] != v[k] for k in ("case", "channel", "frames")):
                raise ValueError("order drift")
            if a[label]["late"] != v[label]["late"]:
                raise ValueError("late drift")
            if label == "single" and a["frames"] >= 10 and a[label] != v[label]:
                raise ValueError("long gap drift")
            ref = a[label]["total"]["delta_db"]
            delta = v[label]["total"]["delta_db"]-ref
            deltas.append(delta)
            if b[label]["total"]["delta_db"] > ref:
                losses.append([i, delta])
        better = sum(1 for x in deltas if x < 0)
        worse = sum(1 for x in deltas if x > 0)
        groups = sum(g["met"] for g in result["groups"][label])
        summary[label] = dict(better=better, worse=worse, groups=groups, worst=max(deltas),
                              best=min(deltas), previous_losses=losses)
        accepted &= better > worse and groups == 10
    result["summary"] = summary
    result["met"] = bool(accepted)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "probe", "sanitized"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(compare(**vars(cli.parse_args())), allow_nan=False))
