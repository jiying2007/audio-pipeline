"""FE-F10-313. Pure render-side routing with separate gap histories."""
import argparse
from functools import lru_cache
from itertools import combinations_with_replacement
import json

from f10_interval_bound import recovery
from f10_snapshot_gate_bound import ARMS, index, read


def choose(q, scores, blocked, old_floor):
    levels = sorted(set(q.values()))

    @lru_cache(None)
    def score(active):
        net = 0
        groups = {}
        for k, pair in scores.items():
            value = pair[int(k in active)]
            net += (value < pair[0]) - (value > pair[0])
            groups.setdefault(k[1:], []).append(value)
        ok = len(groups) == 6 and all(len(g) == 8 and min(g) <= -1 and max(g) <= .3
                                      for g in groups.values())
        return dict(net=net, unsafe_views=len(active & blocked),
                    met=ok and net > 0 and not active & blocked)

    def route(lo, hi):
        return frozenset(k for k, x in q.items() if lo <= x <= hi)

    original = score(route(old_floor, 1))
    if score(frozenset())["net"] != 0:
        raise ValueError("fallback")
    single = sum(score(route(lo, 1))["met"] for lo in levels)
    intervals = sum(score(route(lo, hi))["met"]
                    for lo, hi in combinations_with_replacement(levels, 2))

    def parameters():
        if original["met"] and min(abs(x-old_floor) for x in levels) >= 2**-20:
            return dict(den=16, lo=int(16*old_floor), hi=16, net=original["net"])
        if not intervals:
            return None
        for lower_only in (True, False):
            for bits in range(1, 9):
                d = 1 << bits
                distance = [min(abs(x-i/d) for x in levels) for i in range(d+1)]
                best = None
                for lo in range(d+1):
                    for hi in ([d] if lower_only else range(lo, d)):
                        margin = min(distance[lo] if lo else 1, distance[hi] if hi < d else 1)
                        if margin < 2**-20:
                            continue
                        outcome = score(route(lo/d, hi/d))
                        rank = (outcome["net"], margin, lo, -hi)
                        if outcome["met"] and (best is None or rank > best):
                            best = rank
                if best:
                    return dict(den=d, lo=best[2], hi=-best[3], net=best[0], margin=best[1])
        return None

    return dict(original=original, lower_routes=single, interval_routes=intervals,
                parameters=parameters())


def main(pin, dry_run):
    base = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    other = recovery(read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"))
    keys = set(base)
    if set(other) != keys:
        raise ValueError("coverage")
    trace = read(304, pin)
    if not trace["met"]:
        raise ValueError("observation drift")
    obs = index(trace["rows"], keys)
    history = read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d")
    tests = [index(history[t]["rows"], keys) for t in ("pre", "early", "weak")]
    result = {}
    for a, floor in zip(ARMS, (9/16, 7/8)):
        q = {k: obs[k][a] for k in keys}
        if any(not 0 <= x <= 1 or q[k[0], 1-k[1], k[2]] != x for k, x in q.items()):
            raise ValueError("reference mismatch")
        if dry_run:
            continue
        scores = {k: tuple(d[k][a]["total"]["delta_db"] for d in (base, other)) for k in keys}
        blocked = {k for k in keys if any(t[k]["candidate"][a]["error"] > t[k]["baseline"][a]["error"]
                                          or t[k]["rounding"][a]["beyond"] for t in tests)}
        result[a] = choose(q, scores, blocked, floor)
    if dry_run:
        return dict(views=len(keys))
    return dict(**result, met=all(r["parameters"] for r in result.values()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(cli.parse_args())), allow_nan=False))
