"""FE-F10-307. Select coarse dyadic thresholds on development inputs only."""
import argparse
from fractions import Fraction
from itertools import product
import json
from pathlib import Path

from f10_interval_bound import recovery
from f10_residual_threshold import ratios
from f10_snapshot_gate_bound import ARMS, index, read


def choose(features, values, unsafe, possible):
    for bits in range(1, 9):
        den = 1 << bits
        masks = []
        for axis in range(2):
            grid = []
            for i in range(den+1):
                q = Fraction(i, den)
                dist = min(abs(point[axis]-q) for point in features.values())
                if dist < Fraction(1, 1 << 20):
                    continue
                mask = {k for k, p in features.items() if (p[1] >= q if axis else p[0] <= q)}
                grid.append((i, dist, mask))
            masks.append(grid)
        best = None
        count = 0
        for (u, du, left), (v, dv, right) in product(*masks):
            route = left & right
            if not route or route & unsafe:
                continue
            net = 0
            groups = {}
            for k, pair in values.items():
                x = pair[int(k in route)]
                net += (x < pair[0]) - (x > pair[0])
                groups.setdefault(k[1:], []).append(x)
            if net <= 0 or len(groups) != 6 or not all(
                    len(g) == 8 and min(g) <= -1 and max(g) <= .3 for g in groups.values()):
                continue
            if net not in possible:
                raise ValueError("unreachable net")
            count += 1
            rank = net, min(du, dv), -u, v
            if best is None or rank > best:
                best = rank
        if best:
            net, margin, neg_u, v = best
            return dict(denominator=den, residual_max=-neg_u, agreement_min=v,
                        margin=float(margin), net=net, qualifying=count)
    return None


def main(probe, digest, dry_run):
    limit = read(306, digest)
    if not limit["met"]:
        raise ValueError("no feasible partition")
    base = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    other = recovery(read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"))
    keys = set(base)
    if keys != set(other):
        raise ValueError("coverage")
    obs = index(read(304, "68055f5a3cf11f149cce51dd247f8b7b70a322734e9130fae08d1fec82566a72")["rows"], keys)
    data = read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d")
    tests = [index(data[t]["rows"], keys) for t in ("pre", "early", "weak")]
    r = ratios(probe, dry_run)
    if dry_run:
        return dict(views=len(keys))
    result = {}
    for a in ARMS:
        features = {k: (r[k[:2]+(a,)], Fraction(obs[k][a])) for k in keys}
        values = {k: tuple(d[k][a]["total"]["delta_db"] for d in (base, other)) for k in keys}
        unsafe = {k for k in keys if any(t[k]["candidate"][a]["error"] > t[k]["baseline"][a]["error"]
                                          or t[k]["rounding"][a]["beyond"] for t in tests)}
        result[a] = choose(features, values, unsafe, limit[a]["rectangular_net"])
    return dict(**result, met=all(result.values()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("digest")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(cli.parse_args())), allow_nan=False))
