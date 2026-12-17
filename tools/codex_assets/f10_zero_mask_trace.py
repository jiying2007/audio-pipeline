"""Distinguish upstream release from an inactive mask without changing a vote."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from f10_phase_release import trace
from f10_release_transfer import labels
from f10_release_waves import evidence, setups, sources


def evaluate(selection, reference, parent, probe, dry_run):
    failures = evidence("418.results", selection)["development"]["failures"]
    rows = evidence("374.results", reference)["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    pins = [s.split()[0] for s in base["binary_sha256"].splitlines()]
    pins.extend(["5e088109134e66e86ca7f14793c6668bba69f263752bf2af2e18d45c370a4a73","083abb574af8f01681665379531b9d872d7e3b5c73309587d97b3df75199d92d"])
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries+probes] != pins:
        raise ValueError("binary identity")
    targets = {tuple(r["key"]) for r in failures if r.get("open") == 0 and r["reason"] == "absent"}
    jobs = [r for r in rows if (r["i"], r["offset"], r["k"]) in targets]
    if len(jobs) != 239 or len({r["i"] for r in jobs}) != 239 or any(r["offset"] for r in jobs):
        raise ValueError("selection")
    if dry_run:
        return dict(n=len(jobs))
    setup, load = setups([]), sources()

    def replay(r):
        i = r["i"]
        quiet, cal = setup[r["k"], r["lead"]][:2]
        pair, digest = load(i)
        state, observed = trace(binaries, probes, quiet, cal, pair)
        mask = np.frombuffer(zlib.decompress(bytes.fromhex(r["trace"])), "u1") >> 2
        if (observed != digest or digest != inputs[i]["sha256"]
                or not np.array_equal(mask, state[:, 0])):
            raise ValueError("input or mask drift")
        speech, post = labels(r["start"], r["lead"])
        window = state[post[:20]]
        if window[:, 0].any():
            raise ValueError("unexpected mask")
        released = int(window[:, 6].sum())
        return dict(i=i, k=r["k"], released=released,
                    category="full" if released == 20 else "mixed" if released else "inactive",
                    speech_release=int(state[speech, 6].sum()),
                    before=int(window[0, 7]), after=int(window[-1, 8]))

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(replay, jobs))
    return dict(rows=results, counts=Counter(r["category"] for r in results),
                release_hops=sum(r["released"] for r in results),
                speech_views=sum(r["speech_release"] > 0 for r in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection")
    parser.add_argument("reference")
    parser.add_argument("parent", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), sort_keys=True))
