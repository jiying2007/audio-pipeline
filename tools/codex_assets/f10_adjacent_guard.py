"""FE-F10-208. Bit-exact causal verification against offline consecutive decisions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_pending_pair import ablate, carriers, evidence, pinned, replay, score
from f10_envelope import outputs, measure
from f10_fraction_guard import packed, run, signals


def verify(paths, profile, x, cut=False):
    old, expected = ablate(replay(paths[:2], profile, x))
    echo, ref, _ = signals("jump")
    data = packed(echo+x, ref)
    current = run(paths[2], profile, data)
    if current.tobytes() != expected.tobytes():
        raise ValueError("stream drift")
    if cut:
        size = 389*640
        truncated = data[:size]+bytes(len(data)-size)
        if run(paths[2], profile, truncated)[:389].tobytes() != current[:389].tobytes():
            raise ValueError("future dependence")
    return old, current


def group(paths, saved, targets):
    key = saved["rows"][0]
    profile = key["profile"]
    zero = np.zeros(64000)
    control = verify(paths, profile, zero)
    if [measure(v, zero, 0, 1) for v in outputs(control)] != saved["pure"]:
        raise ValueError("pure comparison drift")
    rows = []
    for r in saved["rows"]:
        x = r["sign"]*targets[r["case"]]
        pair = verify(paths, profile, x, r["case"] == "harmonic" and r["sign"] == 1)
        new = score(pair, control, x)
        if any(new[k] != r[k] for k in new):
            raise ValueError("score drift")
        rows.append(dict(case=r["case"], sign=r["sign"], before=new["before"],
                         after=new["after"], mixed=new["mixed"], paired=new["paired"]))
    return dict(backend=key["backend"], profile=profile, safe=saved["safe"], rows=rows)


def evaluate(parent, baseline, root, san, dry_run):
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(baseline, san, evidence("201.results", "d98ee5bcd8df25e78da933daa306c53309db87a4c3ae37b9a1e0e54b3f638724"))
    saved = evidence("207.results", "a67f7b8bd40937ae0deceb2d4899ee4985febe67b67a50d96e2750f25df57599")["development"]
    if not saved["met"] or len(saved["groups"]) != 4:
        raise ValueError("offline coverage")
    targets = carriers()
    if dry_run:
        return dict(views=8*len(targets))
    def execute(g):
        path = Path(g["rows"][0]["backend"].lower()+("san" if san else ""))/"f10_stream"
        return group([folder/path for folder in (parent, baseline, root)], g, targets)
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups = list(pool.map(execute, saved["groups"]))
    rows = [r for g in groups for r in g["rows"]]
    gains = sum(r["after"] and not r["before"] for r in rows)
    failures = sum((r["before"] and not r["after"]) or max(r["mixed"]+r["paired"]) > 0 for r in rows)
    return dict(met=bool(len(rows)==40 and gains==20 and not failures and all(g["safe"] for g in groups)),
                gains=gains, failures=int(failures), groups=groups)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "baseline", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
