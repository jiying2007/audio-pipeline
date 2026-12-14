"""FE-F10-303. First-return confidence and per-channel residual feasibility."""
import argparse
import json
from pathlib import Path

from f10_interval_bound import recovery
from f10_residual_threshold import ratios
from f10_snapshot_gate_bound import ARMS, index, read


def forced(features, point):
    limit, floor = point
    return frozenset(k for k, (r, q) in features.items() if r <= limit and q >= floor)


def check_order():
    toy = dict(a=(1, 1), b=(1, 1), c=(2, 0), d=(0, 2), e=(2, 2))
    if forced(toy, toy["a"]) != {"a", "b", "d"} or forced(toy, toy["c"]) != set(toy):
        raise ValueError("feature order")


def main(probe, digest, dry_run):
    check_order()
    base = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    other = recovery(read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"))
    keys = set(base)
    if set(other) != keys:
        raise ValueError("recovery keys")
    trace = read(302, digest)
    if not trace["met"]:
        raise ValueError("unverified trace")
    obs = index(trace["rows"], keys)
    data = read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d")
    tests = [index(data[t]["rows"], keys) for t in ("pre", "early", "weak")]
    anchor = read(301, "b226ce90cc02093842a591f3601aaba2a7a017551c6e3bc4b2fdbb53975fd044")
    r = ratios(probe, dry_run)
    if dry_run:
        return dict(views=len(keys))
    features = {}
    stats = {}
    for k in keys:
        for a in ARMS:
            key = (k, a)
            features[key] = (r[k[:2]+(a,)], obs[k][a])
            x, y = (d[k][a]["total"]["delta_db"] for d in (base, other))
            failures = sum(bool(t[k]["rounding"][a]["beyond"]) or
                           t[k]["candidate"][a]["error"] > t[k]["baseline"][a]["error"]
                           for t in tests)
            stats[key] = (x, y, (y < x)-(y > x), failures)

    def score(selected):
        groups = {}
        net = dict.fromkeys(ARMS, 0)
        failed = 0
        for key, (x, y, gain, failures) in stats.items():
            k, a = key
            if key in selected:
                net[a] += gain
                failed += failures
            groups.setdefault((a, *k[1:]), []).append(y if key in selected else x)
        ok = len(groups) == 12 and min(net.values()) > 0 and all(
            len(g) == 8 and min(g) <= -1 and max(g) <= .3 for g in groups.values())
        return ok, failed

    def summary(routes):
        outcomes = [score(s) for s in routes]
        good = [f for ok, f in outcomes if ok]
        return dict(cuts=len(routes), recovering=len(good), minimum_failures=min(good, default=None),
                    protected=sum(f == 0 for _, f in outcomes), met=0 in good)

    limits = set(r.values())
    floors = {v[1] for v in features.values()}
    one = {frozenset()} | {forced(features, (u, 0)) for u in limits}
    if any(anchor[k] != v for k, v in summary(one).items()):
        raise ValueError("residual-only drift")
    routes = one | {forced(features, (u, q)) for u in limits for q in floors}
    upper = {a: sum(gain > 0 and all(stats[j][3] == 0 for j in forced(features, features[key]))
                    for key, (_, _, gain, _) in stats.items() if key[1] == a) for a in ARMS}
    return dict(**summary(routes), optimistic=upper, feature_pairs=len(set(features.values())))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("digest")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(cli.parse_args())), allow_nan=False))
