"""Offline counterfactual only. Never use target labels in a streaming decision."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_release_transfer import labels
from f10_release_waves import evidence, measure, passed, render, setups, sources


def paired(probes, quiet, cal, pair, target):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    header = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    data = header+b"".join(bytes([1+int(flag)])+h.tobytes()
                           for flag, h in zip(np.r_[False, target], hops))
    outputs = []
    for exe in probes:
        p = subprocess.run([exe], input=data, capture_output=True, timeout=30, check=True)
        if p.stderr or (outputs and outputs[0] != p.stdout):
            raise ValueError("probe drift")
        outputs.append(p.stdout)
    frames = np.frombuffer(outputs[0], "=f4").reshape(len(hops), 161)[1:].copy()
    words = frames[:, 160].astype(int)
    if not np.isfinite(frames).all() or not np.array_equal(words, frames[:, 160]):
        raise ValueError("invalid frame")
    frames[:, 160] = words & 3
    return frames, words


def evaluate(selection, reference, parent, probe, dry_run):
    targets = evidence("420.results", selection)["development"]["rows"]
    rows = evidence("374.results", reference)["development"]["rows"]
    meta = {r["i"]: r for r in rows if not r["offset"]}
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    pins = [s.split()[0] for s in base["binary_sha256"].splitlines()]
    pins.extend(["f4978f27070f51555b2bcb342b461bc2380794f74617cb043183a1bdd0700423","a8b0c0f707cc1d2d553bd4f2fc4e1a0688663d1e798a2657cbaaf491378b1d50"])
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries+probes] != pins:
        raise ValueError("binary identity")
    if len(targets) != 131 or len({r["i"] for r in targets}) != 131:
        raise ValueError("selection")
    if dry_run:
        return dict(n=len(targets))
    setup, load = setups([]), sources()
    for exe in probes:
        bad = subprocess.run([exe], input=bytes(161*4+16)+b"\x03"+bytes(320*4),
                             timeout=30, capture_output=True)
        if bad.returncode != 16 or bad.stdout or bad.stderr:
            raise ValueError("bad flag accepted")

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
        before, w = paired(probes, quiet, cal, pair, np.zeros_like(target))
        after, v = paired(probes, quiet, cal, pair, target)
        if (key != digest or digest != inputs[i]["sha256"] or baseline.tobytes() != before.tobytes()
                or not np.array_equal(w >> 2, v >> 2)):
            raise ValueError("baseline or state drift")
        changed = target & ((w & 128) != 0)
        stable = ~(changed | np.r_[False, changed[:-1]])
        if (changed.sum() != r["released"] or not np.array_equal(changed, w != v)
                or before[stable].tobytes() != after[stable].tobytes()):
            raise ValueError("intervention drift")
        old, new = [measure(y, pair, noise, start, voice) for y in (before, after)]
        if old["delta"] != r["delta"]:
            raise ValueError(f"delta drift {i}: {old['delta']} vs {r['delta']}")
        return dict(i=i, k=r["k"], first=r["first"], hops=int(changed.sum()),
                    old=old, new=new, change=float(new["delta"]-old["delta"]),
                    recovered=bool(passed(new)[0]), joint=bool(all(passed(new))))

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(replay, targets))
    return dict(rows=results, improved=sum(r["change"] > 0 for r in results),
                worse=sum(r["change"] < 0 for r in results),
                recovered=sum(r["recovered"] for r in results),
                acoustic=sum(r["joint"] for r in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection")
    parser.add_argument("reference")
    parser.add_argument("parent", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), sort_keys=True))
