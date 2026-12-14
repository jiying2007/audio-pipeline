"""Audit upstream release on the target utterance of delta failures."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from f10_joint_deficits import PINS
from f10_phase_release import trace
from f10_release_transfer import labels
from f10_release_waves import evidence, setups, sources


def damaged(edge, held):
    def rows(n):
        pin = {414: edge, 416: held}.get(n) or PINS[str(n)]
        return evidence(f"{n}.results", pin)["development"]["rows"]

    def key(r):
        return r["index"], r.get("offset", 0)

    anchors = {key(r): r["new"]["score"] for n in (364, 366, 369)
               for r in rows(n) if n == 364 or r["offset"]}
    initial = {key(r): r.get("score", anchors[key(r)]) for r in rows(373)}
    fresh = {key(r): r["old"]["score"] for r in rows(379)}
    if len(initial) != 800 or len(fresh) != 128 or initial.keys() & fresh.keys():
        raise ValueError("cohort")
    initial.update(fresh)
    seen = set()
    targets = {}
    edges, holds = rows(414), rows(416)
    if len(edges) != len(holds):
        raise ValueError("length drift")
    for a, b in zip(edges, holds):
        idx = a["i"], a["off"]
        if (idx in seen or idx != (b["i"], b["off"]) or a["k"] != b["k"]
                or a["new"] != b["old"] or b["old"][:4] != b["new"][:4]):
            raise ValueError("view drift")
        seen.add(idx)
        base = initial[idx]
        before = a.get("score", base)
        after = b.get("score", before)
        if after["delta"] < -.3:
            targets[idx] = after["delta"]
    if seen != initial.keys() or len(targets) != 131:
        raise ValueError("delta coverage")
    return targets


def evaluate(selection, reference, parent, probe, dry_run):
    targets = damaged("fe941d9f2da3ebbd10882e9201fc6c9b2d61e4ad0be8036b1ca63f2fa8a90664", selection)
    rows = evidence("374.results", reference)["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    pins = [s.split()[0] for s in base["binary_sha256"].splitlines()]
    pins.extend(["5e088109134e66e86ca7f14793c6668bba69f263752bf2af2e18d45c370a4a73","083abb574af8f01681665379531b9d872d7e3b5c73309587d97b3df75199d92d"])
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries+probes] != pins:
        raise ValueError("binary identity")
    jobs = [r for r in rows if (r["i"], r["offset"]) in targets]
    if len(jobs) != 131 or len({r["i"] for r in jobs}) != 131 or any(r["offset"] for r in jobs):
        raise ValueError("selection")
    if dry_run:
        return dict(n=len(jobs))
    setup, load = setups([]), sources()

    def replay(r):
        i = r["i"]
        quiet, cal = setup[r["k"], r["lead"]][:2]
        offset = r["offset"]
        pair, digest = load(i)
        state, observed = trace(binaries, probes, quiet, cal, pair)
        mask = np.frombuffer(zlib.decompress(bytes.fromhex(r["trace"])), "u1") >> 2
        if (observed != digest or digest != inputs[i]["sha256"]
                or not np.array_equal(mask, state[:, 0])):
            raise ValueError("input or mask drift")
        target, _ = labels(r["start"], False)
        speech, _ = labels(r["start"], r["lead"])
        window = state[target]
        indices = np.flatnonzero(window[:, 6])
        return dict(i=i, offset=offset, k=r["k"], delta=targets[i, offset],
                    lead_release=int(state[speech & ~target, 6].sum()),
                    first=int(indices[0]) if indices.size else None,
                    released=len(indices), masked=int((window[:, 0] > 0).sum()),
                    inactive=int(((window[:, 0] == 0) & (window[:, 6] == 0)).sum()))

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(replay, jobs))
    return dict(rows=results, counts=Counter(r["k"] for r in results),
                release_hops=sum(r["released"] for r in results),
                speech_views=sum(r["released"] > 0 for r in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection")
    parser.add_argument("reference")
    parser.add_argument("parent", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), sort_keys=True))
