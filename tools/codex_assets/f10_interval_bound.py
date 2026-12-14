"""FE-F10-296. Offline feasibility only. Never emit per-input choices."""
import argparse
import json
from itertools import product

from f10_snapshot_gate_bound import ARMS, bound, index, read


def recovery(data):
    rows = [r for r in data["rows"] if r["frames"] in (1, 2, 3)]
    values = {(r["case"], r["channel"], r["frames"]): r for r in rows}
    if len(rows) != 48 or len(values) != 48:
        raise ValueError("recovery coverage")
    return values


def combine(left, right):
    return {(a+c, b+d) for a, b in left for c, d in right}


def feasible(base, options, shared):
    totals = {(0, 0)}
    count = 0
    for n in (1, 2, 3):
        groups = {}
        for key in sorted(base):
            if key[2] == n:
                groups.setdefault(key[0] if shared else key, []).append(key)
        states = {(0, 0, 0)}
        for group in groups.values():
            choices = [base]
            for new, tests in options:
                if all(t[k]["candidate"][a]["error"] <= t[k]["baseline"][a]["error"]
                       and not t[k]["rounding"][a]["beyond"]
                       for k in group for t in tests for a in ARMS):
                    choices.append(new)
            count += len(choices) > 1
            increments = set()
            for chosen in choices:
                net = [0, 0]
                mask = 0
                valid = True
                for k, (i, arm) in product(group, enumerate(ARMS)):
                    ref = base[k][arm]["total"]["delta_db"]
                    value = chosen[k][arm]["total"]["delta_db"]
                    valid &= value <= .3
                    if value <= -1:
                        mask |= 1 << (2*k[1]+i)
                    net[i] += (value < ref) - (value > ref)
                if valid:
                    increments.add((*net, mask))
            states = {(a+c, b+d, m | p) for a, b, m in states for c, d, p in increments}
        totals = combine(totals, {(a, b) for a, b, m in states if m == 15})
    return dict(safe=count, accepted=sorted((a, b) for a, b in totals if min(a, b) > 0),
                reachable=len(totals))


def aligned(first, second):
    for a, b in zip(first, second):
        if any(a[k][field] != b[k][field] for k in a for field in ("mix", "baseline")):
            raise ValueError("paired input drift")


def main(digest, dry_run):
    base = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    short = read(237, "6c12e0bdfb486c7a34b8dce0a6f5d970a13cae9ada07ff58dd4ed2f2d1a90fc0")
    long = read(295, digest)
    keys = set(product({k[0] for k in base}, range(2), (1, 2, 3)))
    if keys != set(base) or len(keys) != 48:
        raise ValueError("grid")
    options = []
    for matrix, data in ((short["recovery"], short), (read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"), long)):
        new = recovery(matrix)
        if set(new) != keys:
            raise ValueError("recovery keys")
        options.append((new, [index(data[t]["rows"], keys) for t in ("pre", "early", "weak")]))
    aligned(options[0][1], options[1][1])
    if dry_run:
        return dict(pairs=len(keys)*3)
    result = {}
    for shared, label in ((True, "shared"), (False, "split")):
        scenarios = {name: feasible(base, subset, shared) for name, subset in (
            ("fallback", []), ("short", options[:1]), ("long", options[1:]), ("both", options))}
        old = bound(base, *options[0], shared)
        if any(scenarios["short"][k] != old[k] for k in ("safe", "accepted")):
            raise ValueError("exhaustive mismatch")
        if scenarios["fallback"]["reachable"] != 1:
            raise ValueError("missing fallback")
        result[label] = scenarios
    result["met"] = bool(result["shared"]["both"]["accepted"])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("digest")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(parser.parse_args())), allow_nan=False))
