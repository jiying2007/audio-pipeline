"""FE-F10-298. Upper bound when routing precedes knowledge of gap duration."""
import argparse
from hashlib import sha256
from itertools import product
import json

from f10_interval_bound import aligned, recovery
from f10_snapshot_gate_bound import ARMS, ROOT, index, read


def identities(keys):
    buf = (ROOT / "FE_F10_08.results.json").read_bytes()
    if sha256(buf).hexdigest() != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("source drift")
    rows = [r for r in json.loads(buf)["stress"]["rows"] if r["frames"] <= 3]
    observed = {(r["case"], r["channel"], r["frames"]): r["input_sha256"] for r in rows}
    if len(rows) != 48 or set(observed) != keys:
        raise ValueError("source coverage")
    for case, ch, _ in keys:
        if len({observed[case, ch, n] for n in (1, 2, 3)}) != 1:
            raise ValueError("length-dependent source")


def channel(base, options, cases, ch, arm):
    choices = []
    states = {(0, 0)}
    for case in cases:
        keys = [(case, ch, n) for n in (1, 2, 3)]
        allowed = [base]
        for candidate, schedules in options:
            if all(r[k]["candidate"][arm]["error"] <= r[k]["baseline"][arm]["error"]
                   and r[k]["rounding"][arm]["beyond"] == 0 for r in schedules for k in keys):
                allowed.append(candidate)
        choices.append(allowed)
        steps = set()
        for selected in allowed:
            delta = mask = 0
            for bit, k in enumerate(keys):
                x = selected[k][arm]["total"]["delta_db"]
                ref = base[k][arm]["total"]["delta_db"]
                if x > .3:
                    break
                delta += (x < ref) - (x > ref)
                if x <= -1:
                    mask |= 1 << bit
            else:
                steps.add((delta, mask))
        states = {(a+b, m | p) for a, m in states for b, p in steps}
    reachable = {score for score, mask in states if mask == 7}

    # Independently enumerate the at most 3**8 assignments within this channel.
    check = set()
    for assignment in product(*choices):
        score = 0
        for n in (1, 2, 3):
            keys = [(case, ch, n) for case in cases]
            values = [sel[k][arm]["total"]["delta_db"] for sel, k in zip(assignment, keys)]
            if min(values) > -1 or max(values) > .3:
                break
            refs = [base[k][arm]["total"]["delta_db"] for k in keys]
            score += sum((v < r) - (v > r) for v, r in zip(values, refs))
        else:
            check.add(score)
    if check != reachable or 0 not in check:
        raise ValueError("enumeration or fallback mismatch")
    return dict(switchable=sum(len(v) > 1 for v in choices), net=sorted(check))


def main(digest, dry_run):
    base = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    short = read(237, "6c12e0bdfb486c7a34b8dce0a6f5d970a13cae9ada07ff58dd4ed2f2d1a90fc0")
    long = read(295, digest)
    cases = sorted({k[0] for k in base})
    keys = set(product(cases, (0, 1), (1, 2, 3)))
    if len(cases) != 8 or set(base) != keys:
        raise ValueError("grid")
    identities(keys)
    options = []
    for matrix, data in ((short["recovery"], short), (read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"), long)):
        candidate = recovery(matrix)
        if set(candidate) != keys:
            raise ValueError("recovery coverage")
        options.append((candidate, [index(data[t]["rows"], keys) for t in ("pre", "early", "weak")]))
    aligned(options[0][1], options[1][1])
    if dry_run:
        return dict(views=len(keys))
    result = {}
    for arm in ARMS:
        channels = [channel(base, options, cases, ch, arm) for ch in (0, 1)]
        net = sorted({x+y for x in channels[0]["net"] for y in channels[1]["net"]})
        result[arm] = dict(channels=channels, net=net)
    result["met"] = all(max(result[arm]["net"]) > 0 for arm in ARMS)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("digest")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(parser.parse_args())), allow_nan=False))
