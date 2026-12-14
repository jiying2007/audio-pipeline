"""FE-F10-355. Separate speech release and inter-burst decisions on view 625."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_release_waves import measure, model, passed, render, setups, sources, waveform


def evaluate(base, probe, coherence, clipped, dry_run):
    arms = [[p, Path(str(p)+"san")] for p in (base, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != [
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252",
            "1e723bed03cf6f0adf0a8c52bf251f59a2ab9eb647e4c1a5cdaf8e78df56694e",
            "9ddd24befb921a55b46cdf333d4745007129710d031aa062772b1f6920c7dedd"]:
        raise ValueError("probe identity")
    models = [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                    319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", 13),
              model(clipped, "956ef628b3ebd6a4a63f4c9ca477b0c4fa6302bd72a87836e32b95a8c2b61789",
                    328, "acc62ff7a5d97e294dbfc70479dbcfd9d3956aa5ed2bbc30fc9b8ef7c9a14605", 13)]
    pair, key = sources()(625)
    if key != "b4080860943be10da175cd762d7fc4233ca0ffc1d6a25dc7d470024f60473535":
        raise ValueError("input")
    if dry_run:
        return dict(index=625)
    quiet, cal, _, noise, _, voices = setups([])[13, 1]
    start = 157*160
    base_y, digest = render(arms[0], quiet, cal, pair)
    mask = base_y[:, 160] != 0
    speech, _ = models[1][0].labels(start, 1)
    old, new = [m.features(pair)@w > threshold for m, w, threshold in models]
    ids = np.flatnonzero(speech & mask & new)
    j = np.arange(len(mask))
    gap = (j >= 100) & ((j+2)*160 <= start)
    if digest != key or len(ids) != 6 or (gap & speech).any():
        raise ValueError("coverage")
    rows = []
    for bits in range(64):
        request = new.copy()
        request[ids] = [(bits >> i) & 1 for i in range(6)]
        scores = []
        for replace in (False, True):
            if replace:
                request[gap] = old[gap]
            y = waveform(arms[1], quiet, cal, pair, request)
            if not np.array_equal(y[:, 160], base_y[:, 160]):
                raise ValueError("mask")
            if replace and not np.array_equal(first[157:], y[157:]):
                raise ValueError("tail drift")
            if not replace:
                first = y
            scores.append(measure(y, pair, noise, start, .5*voices[1]))
        rows.append(dict(bits=bits, active=[int(t) for i, t in enumerate(ids) if bits & (1 << i)],
                         scores=scores, complete=[all(passed(s)) for s in scores]))
    if (rows[-1]["scores"][0]["delta"] != -0.3925741436383632
            or rows[-1]["scores"][0]["gap"][0] != 2.50955852880147):
        raise ValueError("anchor")
    return dict(ids=ids.tolist(), gap_changes=np.flatnonzero(gap & mask & (old != new)).tolist(), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "probe", "coherence", "clipped"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
