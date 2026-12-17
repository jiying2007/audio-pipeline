"""FE-F10-253. Test the online adjacent-block drop latch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_spatial_drop import evidence, setups, sources
from f10_motion_timing import measure, passed, render


def evaluate(base, new, dry_run):
    arms = [[p, Path(str(p)+"san")] for p in (base, new)]
    pins = ["62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252",
            "c3a035277a68f921a94a9cefbe86ecc066c8b5b968f69f865fb7bf1b950f7286",
            "d93c03313b175fae4f403678bd67037dcc823939c5c9562c7930f376c7ff906e"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != pins:
        raise ValueError("probe identity")
    hard = evidence("242.results", "90daccbf9ac8fd8340a6be205e683e37b0a500dfd41ee99811435153ba1f0e34")["development"]["rows"]
    ids = [r["index"] for r in hard if r["missed"]]
    shift = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]["rows"]
    mix = evidence("178.results", "0eee4a369be9e47bbcb97015182d9364c398668c89f5b75f29a83ab470810eb4")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    if len(set(ids)) != 21:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(ids))
    load = sources()
    quiet, cal, _, noise, _, voices = setups([])[5, 1]

    def trial(i):
        pair, key = load(i)
        ref = shift[i]["scores"] if i < 136 else mix[i-136]
        start = inputs[i]["start"]
        outputs = [render(arm, quiet, cal, pair) for arm in arms]
        if any(d != key for _, d in outputs):
            raise ValueError("identity")
        a, b = [y for y, _ in outputs]
        if np.any((b[:, 160] != 0) & (a[:, 160] != b[:, 160])):
            raise ValueError("other mask changes")
        clipped = pair.copy()
        clipped[210*160:] = 0
        prefix, _ = render(arms[1], quiet, cal, clipped)
        if prefix[:209].tobytes() != b[:209].tobytes():
            raise ValueError("future")
        j = np.flatnonzero(a[:, 160] != b[:, 160])
        speech = j[(j*160 < 16000) | (((j+2)*160 > start) & (j*160 < start+16000))]
        first = (start+16000+159)//160
        post = j[(j >= first) & (j < first+20)]-first
        old, candidate = [measure(y, pair, noise, start, .5*voices[1]) for y in (a, b)]
        if old != ref:
            raise ValueError("baseline")
        return dict(index=i, speech=speech.tolist(), post=post.tolist(), released=j.tolist(),
                    sha256=key, old=old, candidate=candidate,
                    changed=int(np.count_nonzero(a[:, :160] != b[:, :160])))

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(trial, ids))
    a, b = [np.array([passed(r[k]) for r in rows]) for k in ("old", "candidate")]
    safe = all(not r["speech"] and r["post"] for r in rows)
    return dict(met=bool(safe and np.any(~a[:, 3] & b[:, 3]) and not np.any(a & ~b)),
                before=a.sum(axis=0).tolist(), after=b.sum(axis=0).tolist(),
                lost=(a & ~b).sum(axis=0).tolist(), unique=len({r["sha256"] for r in rows}),
                rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "new"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
