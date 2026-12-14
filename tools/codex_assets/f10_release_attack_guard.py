"""Test causal power attack veto against the frozen parent on original views."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from f10_release_transfer import labels
from f10_release_waves import evidence, measure, passed, render, setups, sources


def evaluate(selection, reference, parent, probe, dry_run):
    targets = evidence("420.results", selection)["development"]["rows"]
    rows = evidence("374.results", reference)["development"]["rows"]
    meta = {r["i"]: r for r in rows if not r["offset"]}
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    pins = [s.split()[0] for s in base["binary_sha256"].splitlines()]
    pins.extend(["4fd228396321d72f5d1d99b5044586a1bfad7b461af604e5b8cddfdd7202631b","cfc64cf1e6f3163755b02dba6d2d7a7c34cb708ab881371d204b4974387133f7"])
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries+probes] != pins:
        raise ValueError("binary identity")
    expected = {r["i"]: r["delta"] for r in targets}
    if (len(expected) != 131 or not expected.keys() <= meta.keys() or len(meta) != 640
            or sum(r["offset"] == 0 for r in rows) != 640
            or any(inputs[i]["index"] != i for i in meta)):
        raise ValueError("selection")
    if dry_run:
        return dict(n=len(meta))
    setup, load = setups([]), sources()

    def replay(r):
        i = r["i"]
        row = meta[i]
        quiet, cal, _, noise, _, voices = setup[r["k"], row["lead"]]
        src = original[i-136] if i >= 136 else None
        voice = src["scale"]*voices[("original", "mid").index(src["kind"])] if src else .5*voices[1]
        pair, digest = load(i)
        start = row["start"]
        target, _ = labels(start, False)
        baseline, key = render(binaries, quiet, cal, pair)
        after, observed = render(probes, quiet, cal, pair)
        mask = np.frombuffer(zlib.decompress(bytes.fromhex(row["trace"])), "u1") >> 2
        if (key != digest or observed != digest or digest != inputs[i]["sha256"]
                or not np.array_equal(mask, baseline[:, 160])):
            raise ValueError("baseline drift")
        if i % 32 == 0:
            prefix, _ = render(probes, quiet, cal, pair[:140*160])
            if prefix[:139].tobytes() != after[:139].tobytes():
                raise ValueError("prefix drift")
        changed = mask != after[:, 160]
        stable = ~(changed | np.r_[False, changed[:-1]])
        if (mask[changed].any() or baseline[stable].tobytes() != after[stable].tobytes()):
            raise ValueError("unexpected mask or waveform drift")
        old, new = [measure(y, pair, noise, start, voice) for y in (baseline, after)]
        if i in expected and old["delta"] != expected[i]:
            raise ValueError("delta drift")
        return dict(i=i, k=r["k"], speech=int(changed[target].sum()),
                    changes=int(changed.sum()), old=old, new=new)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(replay, meta.values()))
    def metrics(key):
        a = np.array([passed(r[key]) for r in results])
        return np.column_stack((a, a.all(axis=1)))
    old, new = metrics("old"), metrics("new")
    return dict(rows=results, before=old.sum(axis=0).tolist(), after=new.sum(axis=0).tolist(),
                gains=(~old & new).sum(axis=0).tolist(), losses=(old & ~new).sum(axis=0).tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection")
    parser.add_argument("reference")
    parser.add_argument("parent", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), sort_keys=True))
