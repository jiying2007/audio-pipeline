"""Optimistic bound for switching measured paired actions, never an online selector."""
import argparse
import json
import math

from f10_window_grid import read


def evaluate(full_pin, extra_pin, dry_run):
    levels = read(390, full_pin)["levels"]
    extra = [r for r in read(392, extra_pin)["rows"] if r["active"]]
    actions = {(str(r["percent"]), tuple(r["key"])): r for r in extra}
    if len(actions) != 6 or len(extra) != 6 or set(levels) != {"99", "101"}:
        raise ValueError("inputs")
    if dry_run:
        return dict(extra=len(extra))
    summary, witnesses = {}, []
    for level, data in levels.items():
        rows = data["rows"]
        if len(rows) != 48 or len({tuple(r["key"]) for r in rows}) != 48:
            raise ValueError("coverage")
        for name, expected in (("single", 4), ("double", 2)):
            targets = {}
            for row in rows:
                key = tuple(row["key"])
                field = row[name]
                delta = field["candidate"] - field["base"]
                weak = field["weak"]["error"] - field["baseline"]["error"]
                beyond = field["beyond"]
                target = field["original"] < 0
                if name == "single" and (level, key) in actions:
                    act = actions.pop((level, key))
                    if (field["base"] != act["base"] or delta or weak or beyond
                            or target != act["target"]):
                        raise ValueError("fallback mismatch")
                    delta, weak, beyond = act["recovery_delta"], act["weak_delta"], act["beyond"]
                if not all(map(math.isfinite, (delta, weak, beyond, field["original"]))):
                    raise ValueError("nonfinite")
                if target:
                    safe = delta < 0 and weak <= 0 and beyond == 0
                    targets[key] = safe
                    if not safe:
                        witnesses.append(dict(level=level, branch=name, key=key,
                                              recovery=delta, weak=weak, beyond=beyond))
            if len(targets) != expected or any((i, 1-c, n) not in targets for i, c, n in targets):
                raise ValueError("target identities")
            shared = sum(ok and targets[i, 1-c, n] for (i, c, n), ok in targets.items())
            summary[level+"_"+name] = dict(required=expected, individual=sum(targets.values()),
                                           shared=shared)
    if actions:
        raise ValueError("unused")
    return dict(bounds=summary, witnesses=witnesses, feasible=not witnesses)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("full_pin")
    cli.add_argument("extra_pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
