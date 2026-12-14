"""FE-F10-260. Keep the adjacent energy test, remove only lag-two sign."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_carrier import carriers, evidence, measure, outputs, pinned, replay, score
from f10_fraction_guard import packed, run, signals


def evaluate(parent, candidate, san, dry_run):
    old = evidence("208.results", "25f315ff95a0e0009eed7b7f165a078670960ab67cc986d2e33b8b03152ad15e")
    pinned(parent, san, old)
    pinned(candidate, san, {"driver_hashes": "dd24c2e6ac8d7b54c5fb76b9dccc3372a973e7fd2580ca2c5e78a980ead6246e  mdf/f10_stream\n1bf208c03ba1fedd709d07bf72000b96a65e47a48f13853362ce11c76bb0ba8d  mdfsan/f10_stream\nd1425717fee62984cc379e05fe29c932f2bfb0ae57c3b0df4cbb105665fa645c  nlms/f10_stream\n4ce493fde83e06d6c0349917128cbf860171133580f77c8443a50978c5b0cef6  nlmssan/f10_stream"})
    if dry_run:
        return dict(views=40, controls=4)
    targets = carriers()

    def trial(group):
        profile = group["profile"]
        key = group["backend"].lower()+("san" if san else "")
        paths = [folder/key/"f10_stream" for folder in (parent, candidate)]
        zero = np.zeros(64000)
        pure = replay(paths, profile, zero)
        _, a, b = [measure(v, zero, 0, 1) for v in outputs(pure)]
        echo = [b[w]["power"]-a[w]["power"] for w in ("onset", "late")]
        rows = []
        for r in group["rows"]:
            target = targets[r["case"]]*r["sign"]
            pair = replay(paths, profile, target)
            stats = score(pair, pure, target)
            if stats["before"] != r["after"] or np.any(pair[0]["active"] > pair[1]["active"]):
                raise ValueError("baseline or activity drift")
            if r["case"] == "harmonic" and r["sign"] == 1:
                mic, ref, _ = signals("jump")
                data = packed(mic+target, ref)
                cut = 389*640
                y = run(paths[1], profile, data[:cut]+bytes(len(data)-cut))
                if y[:389].tobytes() != pair[1][:389].tobytes():
                    raise ValueError("prefix")
            added = np.flatnonzero(pair[1]["active"] > pair[0]["active"]).tolist()
            rows.append(dict(case=r["case"], sign=r["sign"], added=added,
                             **{k: stats[k] for k in ("before", "after", "mixed", "paired", "scores")}))
        return dict(backend=group["backend"], profile=profile, echo=echo, rows=rows)

    with ThreadPoolExecutor(max_workers=2) as pool:
        groups = list(pool.map(trial, old["development"]["groups"]))
    rows = [r for g in groups for r in g["rows"]]
    if len(rows) != 40 or len(groups) != 4:
        raise ValueError("coverage")
    gains = sum(r["after"] and not r["before"] for r in rows)
    losses = sum(r["before"] and not r["after"] for r in rows)
    regressions = {k: [sum(1 for r in rows if r[k][j] > 0) for j in range(2)]
                   for k in ("mixed", "paired")}
    safe = all(max(g["echo"]) <= 0 for g in groups)
    return dict(met=gains > 0 and not losses and safe and not any(map(any, regressions.values())),
                gains=gains, losses=losses, pure_safe=safe, regressions=regressions, groups=groups)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
