"""FE-F10-334. Necessary fixed-gate constraints on a constant convex blend."""
import argparse
from fractions import Fraction as F
import json

from f10_snapshot_gate_bound import index, read


def bounds(a, b, low, high):
    if a == b:
        return (F(0), F(1)) if low <= a <= high else (F(1), F(0))
    x, y = sorted(((low-a)/(b-a), (high-a)/(b-a)))
    return max(x, F(0)), min(y, F(1))


def evaluate(pin, dry_run):
    low, high = F(151, 256), F(152, 256)
    if (bounds(low, low, low, high) != (0, 1) or bounds(0, 0, low, high) != (1, 0)
            or bounds(low, 0, low, high) != (0, 0) or bounds(0, low, low, high) != (1, 1)
            or bounds(1, 0, low, high) != (1-high, 1-low)):
        raise ValueError("boundary")
    cosine = read(333, pin)
    keys = {tuple(r["key"]) for r in cosine["rows"]}
    old, new = [index(d["rows"], keys) for d in
                (read(330, "d44021ebec3d01230dd4db815bd4a58d3a8c096f9e90f5eb6a9fcf0201aeab26"), cosine)]
    gates = [(low, high), (low, high), (F(4, 16), F(5, 16))]
    for k in keys:
        expected = [(2, 200+k[2], 0), (4, 199, 0), (4, 200+k[2], 1)]
        for data in (old, new):
            for tag in ("before", "after"):
                events = data[k][tag]
                if (events != data[k[0], 1-k[1], k[2]][tag] or
                        [tuple(e[:3]) for e in events] != expected):
                    raise ValueError("event mismatch")
                for e, (lo, hi) in zip(events, gates):
                    if not 0 <= e[3] <= 1 or e[4] != int(lo <= F(e[3]) <= hi):
                        raise ValueError("decision drift")
    if dry_run:
        return dict(views=len(keys))
    results = {}
    for name, pos, count in (("single", 0, 4), ("double", 2, 2)):
        targets = [tuple(k) for k in cosine["arms"][name]["target"]]
        if len(set(targets)) != count or len(targets) != count:
            raise ValueError("target count")
        lo, hi = gates[pos]
        results[name] = {}
        for mode, eps in (("exact", F(0)), ("relaxed", F(1, 2**20))):
            all_bounds = []
            for k in targets:
                for tag in ("before", "after"):
                    a, b = (F(d[k][tag][pos][3]) for d in (old, new))
                    x, y = bounds(a, b, lo-eps, hi+eps)
                    all_bounds.append((x, y, k, tag))
            left = max(all_bounds, key=lambda t: t[0])
            right = min(all_bounds, key=lambda t: t[1])
            results[name][mode] = dict(feasible=left[0] <= right[1],
                                       lower=str(left[0]), lower_case=left[2:],
                                       upper=str(right[1]), upper_case=right[2:])
    return dict(met=all(r["exact"]["feasible"] for r in results.values()), arms=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
