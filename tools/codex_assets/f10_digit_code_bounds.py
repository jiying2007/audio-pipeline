"""Development-only collision bounds for release codes. No learned policy."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_digit_hold import check, replay, evidence
from f10_digit_joint_hold import joint
from f10_digit_release_sources import actions


def trace(programs):
    def collect(pair, requests, mask, active, y, probes, quiet, cal, noise, start, v, speech, early):
        a, b, extra, long, short = requests
        wire = sum(x.astype(np.uint8) << i for i, x in enumerate((mask, *requests))).tobytes()
        bits = [(np.frombuffer(wire, np.uint8) & (1 << i)) != 0 for i in range(6)]
        if not np.array_equal(actions(*bits), active):
            raise ValueError("encoding")
        arm = joint(mask, a | extra, b, extra, mask & (a | extra | long | short))
        check(programs, wire, arm.tobytes())
        return dict(wire=wire.hex(), onset=int(np.flatnonzero(speech)[0]), first=early.start,
                    removed=np.flatnonzero(speech & active & ~arm).tolist())
    return collect


def bounds(rows, length):
    by_fold = [set() for _ in range(4)]
    data = []
    for row in rows:
        t = row["paired"]
        wire = bytes.fromhex(t["wire"])
        start, end = t["onset"], t["first"]
        if start < length-1 or end+20 > len(wire):
            raise ValueError("window")
        windows = [wire[i+1-length:i+1] for i in range(start, end+20)]
        speech, early = set(windows[:-20]), windows[-20:]
        by_fold[row["fold"]].update(speech)
        data.append((row["fold"], speech, early))
    seen = set.union(*by_fold)
    other = [set.union(*(s for j, s in enumerate(by_fold) if i != j)) for i in range(4)]
    def count(unseen):
        return [bool(unseen), any(x[-1] & 1 for x in unseen),
                any(x[-1] >> 1 for x in unseen),
                any((x[-1] & 1) and (x[-1] >> 1) for x in unseen)]
    views = []
    for i, speech, early in data:
        diff = speech - other[i]
        views.append(count(set(early)-seen) + [bool(diff), any(x[-1] >> 1 for x in diff),
                                               any(x[-1] & 1 for x in diff)])
    return dict(length=length, distinct=len(seen), totals=np.sum(views, axis=0).tolist(),
                weak=np.sum([v for r, v in zip(rows, views) if r["peak"] == 750], axis=0).tolist(),
                views=views)


def evaluate(reference, parent, slow, fast, probe, coherence, support, archive, candidate, dry_run):
    prior = evidence("444.results", reference)["development"]["rows"]
    programs = [candidate, Path(str(candidate)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["ae0d24fecf62806d453c8a92f201ec5a60bd9f67977779eaafbe7e2c8bcc9a39","75005efe79db7d2e62e5eaf217747ae66d83488ea68a7e62512e935964550f05"]:
        raise ValueError("timer identity")
    result = replay("ad2c9e90c6f2e5210086be32c2d2f1f2cb6bbb6b4984224fe80eb795966c42a7", parent, slow, fast, probe, coherence,
                    support, archive, dry_run, intervention=trace(programs))
    if dry_run:
        return result
    rows = result["rows"]
    meta = json.loads((Path(__file__).resolve().parents[2] /
                       "docs/research/frontend-evolution-v1/FE_F10_434_INPUTS.json").read_bytes())
    names = meta["speakers"][:4]
    folds = [names.index(f["path"].split("_")[1]) for f in meta["files"]
             if f["path"].split("_")[1] in names]
    if len(rows) != len(prior):
        raise ValueError("coverage")
    for r, old in zip(rows, prior):
        if (any(r[k] != v for k, v in old.items() if k != "paired")
                or r["paired"]["removed"] != old["paired"]["removed"]):
            raise ValueError("baseline drift")
        r["fold"] = folds[r["index"]]
    if np.bincount([r["fold"] for r in rows]).tolist() != [40]*4:
        raise ValueError("fold coverage")
    return dict(bounds=[bounds(rows, length) for length in (1, 2, 5, 10, 20)], rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
