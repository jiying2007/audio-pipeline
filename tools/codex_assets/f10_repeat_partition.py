"""FE-F10-306. Feasibility for separate first and repeated recovery histories."""
import argparse
import json
from pathlib import Path

from f10_interval_bound import recovery
from f10_residual_threshold import ratios
from f10_return_bound import check_order, forced
from f10_snapshot_gate_bound import ARMS, index, read


def solve(features, values, unsafe):
    def score(route):
        groups = {}
        net = 0
        for k, (x, y) in values.items():
            value = y if k in route else x
            net += (value < x) - (value > x)
            groups.setdefault(k[1:], []).append(value)
        if len(groups) == 6 and all(len(g) == 8 and min(g) <= -1 and max(g) <= .3
                                    for g in groups.values()):
            return net
        return None

    if score(set()) != 0:
        raise ValueError("fallback drift")
    rectangles = {frozenset()} | {
        forced(features, (u, q)) for u, _ in features.values() for _, q in features.values()}
    safe = [s for s in rectangles if not s & unsafe]
    relevant = {k for k, (x, y) in values.items() if x != y}
    unions = {frozenset()}
    for k in sorted(relevant):
        block = forced(features, features[k])
        if not block & unsafe:
            unions |= {u | block for u in unions}

    def verify(route):
        if route & unsafe or any(not forced(features, features[k]) <= route for k in route):
            raise ValueError("closure")
        return score(route)

    for s in safe:
        reduced = frozenset().union(*(forced(features, features[k]) for k in s & relevant))
        if reduced not in unions or reduced & relevant != s & relevant or score(reduced) != score(s):
            raise ValueError("projection drift")
    a = {verify(s) for s in safe} - {None}
    b = {verify(s) for s in unions} - {None}
    if not a <= b or 0 not in a:
        raise ValueError("missing route")
    return dict(rectangles=len(rectangles), safe_rectangles=len(safe),
                projected_unions=len(unions), rectangular_net=sorted(a), monotone_net=sorted(b))


def main(probe, digest, dry_run):
    check_order()
    base = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    corrected = recovery(read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"))
    keys = set(base)
    if keys != set(corrected):
        raise ValueError("coverage")
    data = read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d")
    tests = [index(data[t]["rows"], keys) for t in ("pre", "early", "weak")]
    obs = index(read(304, digest)["rows"], keys)
    old = read(305, "c32e2e62b05edfefd3a10c5f307e0dd92f1e13fefd2c040328569571b165df18")
    residual = ratios(probe, dry_run)
    if dry_run:
        return dict(views=len(keys))
    feats, scores, bad = {}, {}, set()
    for a in ARMS:
        for k in keys:
            feats[a, k] = (residual[k[:2]+(a,)], obs[k][a])
            scores[a, k] = tuple(d[k][a]["total"]["delta_db"] for d in (base, corrected))
            if any(t[k]["candidate"][a]["error"] > t[k]["baseline"][a]["error"]
                   or t[k]["rounding"][a]["beyond"] for t in tests):
                bad.add((a, k))
    result = {}
    for a in ARMS:
        upper = sum(scores[a, k][1] < scores[a, k][0] and
                    not (forced(feats, feats[a, k]) & bad) for k in keys)
        if upper != old["optimistic"][a]:
            raise ValueError("shared bound drift")
        result[a] = solve({k: feats[a, k] for k in keys}, {k: scores[a, k] for k in keys},
                          {k for k in keys if (a, k) in bad})
    result["met"] = all(max(result[a]["monotone_net"]) > 0 for a in ARMS)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("digest")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(parser.parse_args())), allow_nan=False))
