"""Test frozen spatial guard against the parent on original and shifted views."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from f10_timer_shift import variants
from f10_release_transfer import labels
from f10_release_waves import evidence, measure, passed, render, setups, sources


def evaluate(selection, reference, parent, probe, dry_run):
    spec = evidence("423.results", selection)["development"]["selected"]
    if (spec["name"], spec["sign"], spec["step"]) != ("zero", -1, -13):
        raise ValueError("condition")
    targets = evidence("422.results", "6539a8181ffa1bda6ee9c69c120eb335826b41e9dd2253d2ace19bf9781555df")["development"]["rows"]
    rows = evidence("374.results", reference)["development"]["rows"]
    meta = {r["i"]: r for r in rows if not r["offset"]}
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    pins = [s.split()[0] for s in base["binary_sha256"].splitlines()]
    pins.extend(["d0d61c0bdf4eaf0d9730d632d470906e31f5a6127f25c75079688f967efe7f91","dae6ac19fe0dafaaa6000aed17ad444c569489e38963d63c505c2bdf1ddeeb41"])
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries+probes] != pins:
        raise ValueError("binary identity")
    saved = {r["i"]: r["old"] for r in targets}
    def shifted(n, pin):
        return [r for r in evidence(f"{n}.results", pin)["development"]["rows"] if r["offset"]]
    known = shifted(366, "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8")+shifted(369, "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de")
    fresh = shifted(379, "69e1afd877f7c10626e608a2931228f3538178e4b78bd5760f59e071fc1060ac")
    if (len(meta) != 640 or meta.keys() != saved.keys() or len(known) != 160 or len(fresh) != 128
            or len({(r["index"], r["offset"]) for r in known+fresh}) != 288):
        raise ValueError("selection")
    if dry_run:
        return dict(original=len(meta), known=len(known), fresh=len(fresh))
    setup, load = setups([]), sources()

    def replay(r):
        off = r["offset"]
        i = r["index"] if off else r["i"]
        k = r["case"] if off else r["k"]
        src = original[i-136] if i >= 136 else None
        quiet, cal, bg, noise, _, voices = setup[k, src["lead"] if src else 1]
        voice = src["scale"]*voices[("original", "mid").index(src["kind"])] if src else .5*voices[1]
        start = inputs[i]["start"]+off
        target, _ = labels(start, False)
        if off:
            pair = bg.copy()
            pair[start:start+16000] += np.column_stack((voice, dict(variants(voice))[src["mode"]]))
            digest = r["input"]
        else:
            pair, digest = load(i)
            if digest != inputs[i]["sha256"]:
                raise ValueError("original identity")
        after, observed = render(probes, quiet, cal, pair)
        if digest != observed:
            raise ValueError("input drift")
        if i % 32 == 0:
            prefix, _ = render(probes, quiet, cal, pair[:140*160])
            if prefix[:139].tobytes() != after[:139].tobytes():
                raise ValueError("prefix drift")
        if not off:
            mask = np.frombuffer(zlib.decompress(bytes.fromhex(r["trace"])), "u1") >> 2
        rerun = bool(off or i % 32 == 0 or not np.array_equal(mask, after[:, 160]))
        if rerun:
            baseline, key = render(binaries, quiet, cal, pair)
            if key != digest or (not off and not np.array_equal(mask, baseline[:, 160])):
                raise ValueError("baseline drift")
            mask = baseline[:, 160]
            old = measure(baseline, pair, noise, start, voice)
            if not off and old != saved[i]:
                raise ValueError("score drift")
        else:
            old = saved[i]
        new = measure(after, pair, noise, start, voice)
        changed = mask != after[:, 160]
        stable = ~(changed | np.r_[False, changed[:-1]])
        if (mask[changed].any() or (rerun and baseline[stable].tobytes() != after[stable].tobytes())
                or (not changed.any() and new != old)):
            raise ValueError("unexpected mask or waveform drift")
        return dict(i=i, off=off, k=k, outside=int(changed[~target].sum()), rerun=rerun,
                    hops=np.flatnonzero(changed).tolist(), old=old, new=new)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(replay, meta.values()))
        if [[r["i"], j] for r in results for j in r["hops"]] != spec["hits"]:
            raise ValueError("event keys")
        first = summarize(results)
        groups = dict(original=first)
        if first["gains"][0] and not any(first["losses"]):
            for name, jobs in (("known", known), ("fresh", fresh)):
                part = list(pool.map(replay, jobs))
                groups[name] = summarize(part)
                results.extend(part)
    return dict(groups=groups, rows=[r for r in results if r["hops"]],
                scores_sha256=hashlib.sha256(json.dumps(results, sort_keys=True).encode()).hexdigest())


def summarize(results):
    def metrics(key):
        a = np.array([passed(r[key]) for r in results])
        return np.column_stack((a, a.all(axis=1)))
    old, new = metrics("old"), metrics("new")
    return dict(n=len(results), rerun=sum(r["rerun"] for r in results),
                outside=sum(r["outside"] for r in results), hops=sum(len(r["hops"]) for r in results),
                before=old.sum(axis=0).tolist(), after=new.sum(axis=0).tolist(),
                gains=(~old & new).sum(axis=0).tolist(), losses=(old & ~new).sum(axis=0).tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection")
    parser.add_argument("reference")
    parser.add_argument("parent", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), sort_keys=True))
