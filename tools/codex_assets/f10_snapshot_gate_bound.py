"""FE-F10-239. Offline upper bound for paired short-gap switches."""
import argparse
import hashlib
import json
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "docs/research/frontend-evolution-v1"
ARMS = ("single", "double")


def read(n, digest):
    raw = (ROOT / f"FE_F10_{n}.results.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("input drift")
    return json.loads(raw)["development"]


def index(rows, keys):
    result = {tuple(r["key"]): r for r in rows}
    if len(rows) != 48 or set(result) != keys:
        raise ValueError("paired coverage")
    return result


def bound(base, new, tests, shared):
    groups = {}
    for k in sorted(tests[0]):
        groups.setdefault(k[::2] if shared else k, []).append(k)
    safe = [g for g in groups.values() if all(
        test[k]["candidate"][a]["error"] <= test[k]["baseline"][a]["error"]
        for k in g for test in tests for a in ARMS)]
    reachable = set()
    accepted = set()
    for bits in product((False, True), repeat=len(safe)):
        selected = {k for bit, group in zip(bits, safe) if bit for k in group}
        scores = {}
        net = []
        for a in ARMS:
            count = 0
            for k in tests[0]:
                score = (new if k in selected else base)[k][a]["total"]["delta_db"]
                ref = base[k][a]["total"]["delta_db"]
                count += (score < ref) - (score > ref)
                scores.setdefault((a, *k[1:]), []).append(score)
            net.append(count)
        reachable.add(tuple(net))
        if min(net) > 0 and all(min(v) <= -1 and max(v) <= .3 for v in scores.values()):
            accepted.add(tuple(net))
    if (0, 0) not in reachable:
        raise ValueError("fallback missing")
    return dict(groups=len(groups), safe=len(safe), reachable=sorted(reachable),
                accepted=sorted(accepted))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    old = read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea")
    data = read(237, "6c12e0bdfb486c7a34b8dce0a6f5d970a13cae9ada07ff58dd4ed2f2d1a90fc0")
    base, new = [{(r["case"], r["channel"], r["frames"]): r
                  for r in d["rows"] if r["frames"] <= 3} for d in (old, data["recovery"])]
    keys = set(product({k[0] for k in base}, range(2), (1, 2, 3)))
    if len(keys) != 48 or keys != set(base) or keys != set(new):
        raise ValueError("recovery coverage")
    tests = [index(data[t]["rows"], keys) for t in ("pre", "early", "weak")]
    if args.dry_run:
        return dict(pairs=sum(map(len, tests)))
    shared = bound(base, new, tests, True)
    split = bound(base, new, tests, False)
    return dict(shared=shared, split=split, met=not shared["accepted"])


if __name__ == "__main__":
    print(json.dumps(main(), allow_nan=False))
