"""Screen individual spatial cues on the frozen attack events."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import zlib
import subprocess

import numpy as np

from f10_release_transfer import labels
from f10_release_waves import evidence, measure, setups, sources


def evaluate(selection, reference, probe, dry_run):
    targets = evidence("422.results", selection)["development"]["rows"]
    rows = evidence("374.results", reference)["development"]["rows"]
    meta = {r["i"]: r for r in rows if not r["offset"]}
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    probes = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in probes] != ["05a4cb6b4b43b7454c87dc977576e98ce23063a48ab5136a2877b4f408c5ebb4","c78567f2d7fe95dbffd981f2528223051124bf839782bcd5f11371953ca89aeb"]:
        raise ValueError("binary identity")
    expected = {r["i"]: r for r in targets}
    if len(meta) != 640 or meta.keys() != expected.keys():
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
        hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
        payload = b"".join(bytes([1])+hop.tobytes() for hop in hops)
        data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()+payload
        if hashlib.sha256(payload).hexdigest() != digest or digest != inputs[i]["sha256"]:
            raise ValueError("input drift")
        raw = None
        for exe in probes:
            run = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
            if run.stderr or (raw is not None and raw != run.stdout):
                raise ValueError("probe drift")
            raw = run.stdout
        frames = np.frombuffer(raw, dtype=[("y", "=f4", 161), ("x", "=f8", 3)])[1:]
        y, x = frames["y"], frames["x"]
        mask = np.frombuffer(zlib.decompress(bytes.fromhex(row["trace"])), "u1") >> 2
        changed = mask != y[:, 160]
        saved = expected[i]
        if (changed.sum() != saved["changes"] or changed[target].sum() != saved["speech"]
                or mask[changed].any() or not np.isfinite(x).all()
                or measure(y, pair, noise, start, voice) != saved["new"]):
            raise ValueError("422 drift")
        recovered = saved["old"]["delta"] < -.3 <= saved["new"]["delta"]
        return [(i, j, target[j], recovered, *x[j]) for j in np.flatnonzero(changed)]

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(replay, meta.values()))
    events = np.array([event for row in results for event in row])
    focus = (events[:, 2] == 1) & (events[:, 3] == 1)
    outside = events[:, 2] == 0
    ranking = []
    for feature, name in enumerate(("peak", "zero", "contrast")):
        for sign in (1, -1):
            best = None
            for step in range(-64, 65):
                hit = sign*events[:, feature+4] > step/32.
                score = [len(np.unique(events[hit & focus, 0])), int((hit & focus).sum()), int(hit.sum())]
                if (hit & outside).any() or not score[0]:
                    continue
                if best is None or score > best["score"]:
                    best = dict(name=name, sign=sign, step=step, score=score,
                                hits=events[hit, :2].astype(int).tolist())
            if best:
                ranking.append(best)
    ranking.sort(key=lambda r: r["score"], reverse=True)
    return dict(events=len(events), outside=int(outside.sum()), focus=int(focus.sum()),
                digest=hashlib.sha256(events.astype("<f8").tobytes()).hexdigest(),
                ranking=ranking, selected=ranking[0] if ranking else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection")
    parser.add_argument("reference")
    parser.add_argument("probe", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), sort_keys=True))
