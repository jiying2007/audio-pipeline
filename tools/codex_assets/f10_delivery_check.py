"""Offline F10 record audit. Does not replay audio or verify target hardware."""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import sys


PINS = {
    450: "ff37c8dc63fa4c9edd78afd4969794be9da6f5965e23471550df61a368f7b099",
    451: "ccbb3a4d1850114d9472e653a6d6b5c75b93e1e9aa4cd788700eb10e32563ab8",
    452: "47384cbbc49535b17729614e55336eb846c5a4e540e83b25ace8a404b07b0b4f",
    453: "b0d33c550e2280bd46b765abe1a812cb952b427806846159d4519b479bef7e1e",
    454: "1a6f23d32730d5a8f9d9d3b9ab38f6fe498adbbe3c139629f02becfbca950f41",
    455: "3e77e80c8a507259b692aa5a05686c9f5774ceb9f2787cb3f840ac88899eb0fc",
}
LENGTHS = (1, 2, 3, 10, 100)


def require(ok, context):
    if not ok:
        raise ValueError(context)


def coverage(rows, keys, expected):
    actual = [tuple(row[k] for k in keys) for row in rows]
    require(len(set(actual)) == len(actual) and set(actual) == set(expected), str(keys))


def read(root):
    records = {}
    for n, pin in PINS.items():
        data = (root / f"FE_F10_{n}.results.json").read_bytes()
        require(hashlib.sha256(data).hexdigest() == pin, f"digest {n}")
        doc = json.loads(data)
        require(doc["repeat_equal"] and doc["host_tests"] == [66, 66, 61, 61], f"replay {n}")
        records[n] = doc["evaluation" if n in (453, 455) else "development"]
    return records


def protected(row):
    a, b = row["normal"], row["candidate"]
    windows = ("onset", "late")
    if row["scene"] in ("weak", "double"):
        if row["scene"] == "weak" and b["late"]["projection"]-a["late"]["projection"] < .03:
            return False
        return all(b[k]["relative_error"] <= a[k]["relative_error"] for k in windows)
    return all(b[k]["power"] <= a[k]["power"]*10**.03 for k in windows)


def recovery(values):
    return max(values) <= .3 and min(values) <= -1.


def acoustic(metrics):
    return [metrics["delta"] >= -.3, *(v >= 3 for v in metrics["gap"]+metrics["end"])]


def audit(data):
    original = data[450]
    gap = original["gap"]["rows"]
    coverage(gap, ("case", "channel", "frames"),
             product((3, 4, 7, 8, 11, 12, 15, 16), (0, 1), LENGTHS))
    gap_pass = sum(recovery([r["total"]["delta_db"] for r in gap
                             if r["channel"] == c and r["frames"] == n])
                   for c, n in product((0, 1), LENGTHS))
    backends, profiles = ("MDF", "NLMS"), ("call", "assistant")
    joint = original["joint"]["rows"]
    coverage(joint, ("backend", "profile", "scene"),
             product(backends, profiles, ("echo", "jump", "tone", "double", "weak", "interference")))
    stress = data[455]["pressure"]["rows"]
    coverage(stress, ("backend", "profile", "case"),
             product(backends, profiles, ("lag37", "lag240", "two", "negative")))
    motion = original["motion"]["rows"]
    coverage(motion, ("case",), product((5, 13)))
    for row in motion:
        coverage(row["speech"], ("scale",), product((1., .5)))
    spatial = all(min(r["drop"]) >= 3 and r["bypass"] == 3 and
                  all(x["delta"] >= -.3 for x in r["speech"]) for r in motion)
    new, arm = data[451], data[454]
    coverage(new["rows"], ("k", "scale", "fold"), product((5, 13), (0., 1., .5), range(4)))
    coverage(arm["rows"], ("k", "scale"), product((5, 13), (0., 1., .5)))
    new_ok = new["bypass"] == 6 and all(min(r["values"]) >= (-.3 if r["scale"] else 3)
                                         for r in new["rows"])
    arm_ok = (arm["checked"] == data[452]["checked"] == 52800 and arm["bypass"] == 6
              and all(r["identical"] and r["max_error"] == 0 and r["host"] == r["arm"]
                      and min(r["arm"]) >= (-.3 if r["scale"] else 3) for r in arm["rows"]))
    groups = data[455]["ev2"]["groups"]
    coverage(groups, ("schedule", "frames"), product(("single", "double"), LENGTHS))
    ev2 = sum(len(r["values"]) == 4 and recovery(r["values"]) for r in groups)
    require(len(data[455]["speech"]["rows"]) == 176, "public protection coverage")
    views = data[453]["rows"]
    coverage(views, ("index", "k", "peak"), product(range(60), (5, 13), (750, 3000)))
    losses = passed = combined = 0
    for r in views:
        before, after = acoustic(r["metrics"]), acoustic(r["paired"]["metrics"])
        losses += sum(a and not b for a, b in zip(before, after))
        passed += all(after)
        flags = r["paired"]["stats"]
        ok = not any(flags[:2]) and all(flags[2:4]) and all(after)
        require(flags[4:] == [all(after), ok], "inconsistent score summary")
        combined += ok
    base = (gap_pass == 10 and all(map(protected, joint)) and spatial
            and original["joint"]["metric_delta"] == 0 and original["isolation"]["extent_cases"] == 6)
    extended = (base and new_ok and arm_ok and all(map(protected, stress))
                and ev2 == 10 and combined == 240 and losses == 0)
    return dict(original=base, gap_groups=gap_pass, protection=sum(map(protected, joint)),
                motion=spatial, motion_four_folds=new_ok, pressure=sum(map(protected, stress)),
                arm_emulation=arm_ok, ev2_groups=ev2, speech_acoustic=passed,
                speech_joint=combined, lost_items=losses, extended=extended)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    cli.add_argument("--scope", choices=("original", "extended"), default="extended")
    cli.add_argument("--dry-run", action="store_true", help="verify record identities only")
    args = cli.parse_args()
    try:
        records = read(args.root / "docs/research/frontend-evolution-v1")
        if args.dry_run:
            print(json.dumps(dict(records=len(records), scored=False)))
            return 0
        report = audit(records)
        print(json.dumps(dict(scope=args.scope, **report), sort_keys=True))
        return 0 if report[args.scope] else 1
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
