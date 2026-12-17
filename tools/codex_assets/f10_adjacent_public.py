"""FE-F10-212. Locked public retest of the consecutive residual condition."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_fraction_public import evidence, measure, pinned, recordings, replay, score


def evaluate(parent, root, ami, p808, arrays, dry_run):
    pinned(parent, False, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, False, evidence("208.results", "25f315ff95a0e0009eed7b7f165a078670960ab67cc986d2e33b8b03152ad15e"))
    if not evidence("210.results", "e1f0ce45ea0b4ec7569f5809af712b69b40780ae1c2621c2c8a16908b472c398")["development"]["met"]:
        raise ValueError("development gate")
    old = evidence("162.results", "1c2569f0c236c0f2c01a70419d516027029486058ebf887b81704672c6722a40")["evaluation"]
    records = evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")["evaluation"]["rows"]
    data = recordings(ami, p808, arrays)
    jobs = [(r, jump, old["rows"][2*i+int(jump)]) for i, r in enumerate(records)
            for jump in (False, True)]
    if len(jobs) != 352 or len(data) != 22 or any(j != v["jump"] for _, j, v in jobs):
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs), inputs=len(data))
    paths = parent, root
    controls, echoes = [], {}
    for r in old["controls"]:
        key = tuple(r["key"])
        x = np.zeros(64000)
        _, a, b = replay(paths, key, x)
        if measure(a, x, 0, 1) != r["score"]:
            raise ValueError("control drift")
        echoes[key] = a, b
        out = measure(b, x, 0, 1)
        controls.append(dict(key=key, score=out, met=bool(all(
            out[w]["power"] <= r["score"][w]["power"] for w in out))))
    if len(echoes) != 8:
        raise ValueError("controls")
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda job: score(paths, echoes, data, *job), jobs))
    losses = sum(v["before"] and not v["after"] for v in rows)
    gains = sum(v["after"] and not v["before"] for v in rows)
    count = sum(v["regression"] for v in rows)
    safe = all(c["met"] for c in controls)
    previous = evidence("204.results", "5ac00ba22d1e959b6e7605a565f8a2f36338181cdf93550a3ad838703e0cbf56")["evaluation"]["rows"]
    if len(previous) != len(rows) or any(
            any(a[k] != b[k] for k in ("jump", "weak", "before", "valid", "before_joint"))
            for a, b in zip(previous, rows)):
        raise ValueError("historical order drift")
    transfers = {}
    for key in ("regression", "after", "joint"):
        transfers[key] = [[i for i, (a, b) in enumerate(zip(previous, rows))
                           if (a[key], b[key]) == state]
                          for state in ((True, False), (False, True), (True, True))]
    if len(transfers["regression"][0]+transfers["regression"][2]) != 15:
        raise ValueError("regression coverage")
    return dict(transfers=transfers, all_resolved=count == 0, met=safe and all(v["joint"] for v in rows),
                hypothesis=bool(safe and gains and not (losses or count)), gains=gains,
                losses=losses, regressions=count, controls=controls, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root", "ami", "p808", "arrays"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
