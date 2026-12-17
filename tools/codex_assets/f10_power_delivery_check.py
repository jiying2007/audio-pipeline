"""Recompute the 481 research candidate metrics from pinned records, without audio."""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import sys

from f10_delivery_check import acoustic, audit, coverage, read, require


def load(root, n, pin, role):
    buf = (root / f"FE_F10_{n}.results.json").read_bytes()
    require(hashlib.sha256(buf).hexdigest() == pin, f"digest {n}")
    result = json.loads(buf)
    require(result["repeat_equal"] and result["host_tests"] == [66, 66, 61, 61], f"repeat {n}")
    require(result["sanitizer_equal"], f"sanitizer {n}")
    return result[role]


def score(rows, size):
    coverage(rows, ("index", "k", "peak"), product(range(size), (5, 13), (750, 3000)))
    total = joint = lost = damaged = 0
    for row in rows:
        new = row["paired"]
        before, after = (acoustic(r["metrics"]) for r in (row, new))
        lost += sum(x and not y for x, y in zip(before, after))
        damaged += not after[0]
        flags = new["stats"]
        ok = not any(flags[:2]) and all(flags[2:4]) and all(after)
        require(flags[4:] == [all(after), ok], "score mismatch")
        total += all(after)
        joint += ok
    return dict(acoustic=total, joint=joint, lost=lost, damaged=damaged, views=len(rows))


def run(root, dry):
    legacy = read(root)
    dev = load(root, 481, "a9aa811960a05e4e9f68d00166bbfc83373fc22cb6fa596e80446147fd09cf10", "development")
    fixed = load(root, 482, "bdd584154b5a3aca4a9d3e81f30c0e97cd54afc760058dd5847cb3bab910d950", "evaluation")
    if dry:
        return dict(records=len(legacy)+2, scored=False)
    baseline = audit(legacy)
    coverage(fixed["original"], ("k", "scale"), product((5, 13), (0., .5, 1.)))
    motion = all(min(r["values"]) >= (-.3 if r["scale"] else 3.) for r in fixed["original"])
    require(motion == fixed["met"], "original mismatch")
    original = baseline["original"] and motion and fixed["bypass"] == 6
    development = score(dev["rows"], 40)
    evaluation = score(fixed["rows"], 60)
    require((evaluation["joint"] == 240) == fixed["joint"], "joint mismatch")
    extended = (original and baseline["motion_four_folds"] and baseline["arm_emulation"]
                and baseline["pressure"] == 16 and baseline["ev2_groups"] == 10
                and evaluation["joint"] == 240 and not evaluation["lost"]
                and not any(fixed["versus425"]["losses"]))
    return dict(original=original, extended=extended, ev2_groups=baseline["ev2_groups"],
                original_motion=motion, development=development, evaluation=evaluation)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    cli.add_argument("--scope", choices=("original", "extended"), default="extended")
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    try:
        result = run(args.root / "docs/research/frontend-evolution-v1", args.dry_run)
        print(json.dumps(result, sort_keys=True))
        return 0 if args.dry_run or result[args.scope] else 1
    except (ValueError, OSError, TypeError, IndexError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
