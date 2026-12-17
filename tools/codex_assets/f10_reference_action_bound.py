"""FE-F10-336. Optimistic limit for one shared reference-only correction per gap."""
import argparse
from itertools import product
import json

from f10_interval_bound import recovery
from f10_snapshot_gate_bound import index, read


def evaluate(pin, dry_run):
    base, full, routed = [recovery(read(n, digest)) for n, digest in [
        (136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"),
        (293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"),
        (314, "55c9e0d1545598eb992b34f8b4a7ce05496c257975e9fc7983ad0adb570ed4ac")]]
    keys = set(base)
    if set(full) != keys or set(routed) != keys:
        raise ValueError("input keys")
    tests = read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d")
    paired = [index(tests[t]["rows"], keys) for t in ("pre", "early", "weak")]
    try:
        index(tests["pre"]["rows"][:-1], keys)
    except ValueError:
        pass
    else:
        raise ValueError("accepted missing row")
    targets, forbidden = set(), set()
    for k in keys:
        a, b, c = [r[k]["single"] for r in (base, full, routed)]
        if c not in (a, b):
            raise ValueError("unexpected branch")
        if c["total"]["delta_db"] < a["total"]["delta_db"]:
            targets.add(k)
        if any(r[k]["candidate"]["single"]["error"] > r[k]["baseline"]["single"]["error"]
               or r[k]["rounding"]["single"]["beyond"] for r in paired):
            forbidden.add(k)
    if len(targets) != 4 or any((i, 1-ch, n) not in targets for i, ch, n in targets):
        raise ValueError("target channels")
    stress = [r for r in read(315, pin)["rows"] if r["arm"] == "single"]
    if len(stress) != 16 or {(tuple(r["key"]), r["onset"]) for r in stress} != set(
            product(targets, (160, 175, 176, 190))):
        raise ValueError("stress coverage")
    if any(r["status"] != "retained" or r["identical_mixed"] for r in stress):
        raise ValueError("inactive stress")
    failed = {tuple(r["key"]) for r in stress if r["beyond"]
              or r["candidate"]["error"] > r["baseline"]["error"]}
    if dry_run:
        return dict(views=len(keys))
    cases = sorted({k[0] for k in keys})
    if len(cases) != 8 or keys != set(product(cases, (0, 1), (1, 2, 3))):
        raise ValueError("groups")
    result = {}
    for name, unsafe in (("scheduled", forbidden), ("including_known_stress", forbidden | failed)):
        groups = []
        for n in (1, 2, 3):
            def values(i, ch, enable):
                k = i, ch, n
                return (full if enable else base)[k]["single"]["total"]["delta_db"]

            allowed, upper = set(), 0
            for i in cases:
                diffs = [values(i, ch, True)-values(i, ch, False) for ch in (0, 1)]
                if max(diffs) <= 0 and not any((i, ch, n) in unsafe for ch in (0, 1)):
                    allowed.add(i)
                    upper += sum(x < 0 for x in diffs)
            best, valid = -1, 0
            for flags in product((False, True), repeat=8):
                active = {i for i, flag in zip(cases, flags) if flag}
                if not active <= allowed:
                    continue
                scores = [[values(i, ch, i in active) for i in cases] for ch in (0, 1)]
                if not all(min(s) <= -1 and max(s) <= .3 for s in scores):
                    continue
                valid += 1
                gain = sum(values(i, ch, True) < values(i, ch, False)
                           for i in active for ch in (0, 1))
                best = max(best, gain)
            if best > upper:
                raise ValueError("upper bound")
            groups.append(dict(frames=n, feasible_count=valid, best=best, upper=upper))
        result[name] = dict(groups=groups, best=sum(g["best"] for g in groups)
                            if all(g["feasible_count"] for g in groups) else None,
                            original_blocked=sorted(targets & unsafe))
    best = result["including_known_stress"]["best"]
    return dict(met=best is not None and best >= 4, bounds=result, stress_failed=sorted(failed))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
