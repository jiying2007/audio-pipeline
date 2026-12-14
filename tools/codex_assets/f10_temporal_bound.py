"""FE-F10-219. Check a monotone temporal release bound without tuning a detector."""
import argparse
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_phase_controls import RATE, evidence, setups, variants
from f10_phase_ratio import trace


def frontier(points):
    # Sort by current ratio. Keep only increases of the largest prior ratio.
    groups = {}
    for group, now, past, index, hop in sorted(points):
        xs, peaks = groups.setdefault(group, ([], []))
        if not peaks or past > peaks[-1][0]:
            xs.append(now)
            peaks.append((past, index, hop))
    return groups


def witness(groups, point):
    group, now, past, _, _ = point
    xs, peaks = groups.get(group, ([], []))
    pos = bisect_right(xs, now)-1
    if pos >= 0 and peaks[pos][0] >= past:
        return [peaks[pos][1], peaks[pos][2], xs[pos], peaks[pos][0]]
    return None


def check():
    points = [(0, 1, 1, 0, 2), (0, 1, 3, 1, 3), (0, 2, 2, 2, 4), (1, 2, 0, 3, 5)]
    groups = frontier(points)
    for g in range(3):
        for x in range(4):
            for y in range(5):
                hit = witness(groups, (g, x, y, 0, 0))
                matches = [[i, j, a, b] for k, a, b, i, j in points if k == g and a <= x and b >= y]
                if (hit is not None and hit not in matches) or (hit is None and matches):
                    raise ValueError("dominance or equality")


def points(states, index, start, lead, temporal):
    first = (start+RATE+159)//160
    speech, post = [], []
    for j in np.flatnonzero((states[:, 0] != 0) & (states[:, 2] == 1)).tolist():
        group = "".join(str(int(x)) for x in states[j, :7])
        prev = float(states[j-10, 10]) if temporal and j >= 10 else -1.
        point = (group+("+" if prev >= 0 else "-"), float(states[j, 10]), prev, index, j)
        if (lead and j*160 < RATE) or ((j+2)*160 > start and j*160 < start+RATE):
            speech.append(point)
        if first <= j < first+20:
            post.append(point)
    return speech, post


def audit(streams, targets):
    groups = frontier(p for speech, _ in streams for p in speech)
    rows = []
    for i in targets:
        post = streams[i][1]
        hits = [witness(groups, p) for p in post]
        rows.append(dict(index=i, absent=not post, missed=all(h is not None for h in hits),
                         frames=[[g, j, x, y, h] for (g, x, y, _, j), h in zip(post, hits)]))
    return dict(missed=sum(r["missed"] for r in rows), absent=sum(r["absent"] for r in rows), rows=rows)


def evaluate(parent, probe, dry_run):
    check()
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    source = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]["rows"]
    keys = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    scores = evidence("178.results", "0eee4a369be9e47bbcb97015182d9364c398668c89f5b75f29a83ab470810eb4")["development"]["rows"]
    prior = evidence("218.results", "027fcd43b216bbf4942b74283721e1a986f6b562890b1b71fac10634b1bbb022")["development"]["rows"]
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    expected = [s.split()[0] for s in base["binary_sha256"].splitlines()]
    expected += ["7178cec332678703093b1059ae75d80f438f8a8f50cbe2e1cff34cd4056aac82","edfc7b4e59ebb39591c967d2472ac0b8c6ae456440888b12d0cc8a8230af962a"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries+probes] != expected:
        raise ValueError("program identity")
    failures = [i+136 for i, s in enumerate(scores) if s["end"][0] < 3]
    if not (len(source) == len(keys) == len(prior) == 136 and len(original) == len(scores) == 512
            and len(failures) == 110 and all(r["scores"]["end"][0] < 3 for r in source)):
        raise ValueError("coverage")
    hashes = [r["sha256"] for r in keys+original]
    if dry_run:
        return dict(views=len(hashes), unique=len(set(hashes)))
    setup = setups([binaries])

    def trial(i):
        if i < 136:
            r = source[i]
            case, lead, kind, scale, start = 5, 1, 1, .5, 157*160+r["offset"]
        else:
            r = original[i-136]
            case, lead, start = r["case"], r["lead"], r["hop"]*160
            kind, scale = ("original", "mid").index(r["kind"]), r["scale"]
        quiet, cal, bg, _, _, voices = setup[case, lead]
        v = scale*voices[kind]
        pair = bg.copy()
        pair[start:start+RATE] += np.column_stack((v, dict(variants(v))[r["mode"]]))
        states, key = trace(binaries, probes, quiet, cal, pair)
        if key != hashes[i]:
            raise ValueError("stimulus drift")
        return points(states, i, start, lead, True), points(states, i, start, lead, False)

    with ThreadPoolExecutor(max_workers=3) as pool:
        temporal, control = zip(*pool.map(trial, range(len(hashes))))
    old = audit(control[:136], range(136))
    if [r["missed"] for r in old["rows"]] != [r["bound_miss"] for r in prior] or old["missed"] != 65:
        raise ValueError("historical bound")
    targets = list(range(136))+failures
    baseline = audit(control, targets)
    result = audit(temporal, targets)
    if any(a["missed"] and not b["missed"] for a, b in zip(result["rows"], baseline["rows"])):
        raise ValueError("adding history cannot shrink the available rule class")
    return dict(met=result["missed"] == 0, unique=len(set(hashes)), control=baseline["missed"],
                phase_only=audit(temporal[:136], range(136))["missed"], **result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False, separators=(",", ":")))
