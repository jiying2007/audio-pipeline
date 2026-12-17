"""FE-F10-106. Evaluation only, same fixed EV2 views as batch 15."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from gap_external import ROOT, LENGTHS, audio, deviation, inspect_wav, load_lock, sha256_file
from repeat_gap import run


def evaluate(folder, probe):
    lock = ROOT / "validation/hosted_aec.datasets.lock.json"
    if sha256_file(lock) != "5e8727eb88fffa4a1dc774cb64fb070fc09a8249c8382a5fe4f30cb04e6aeffc":
        raise ValueError("lock drift")
    source = ROOT / "docs/research/frontend-evolution-v1/FE_F10_15.results.json"
    old = json.loads(source.read_text())["external"]
    controls = {(r["case"], r["frames"]): r for r in old["rows"]}
    rows = []
    for case in load_lock(lock)["cases"]:
        paths = {k: folder / "cases" / case["id"] / (k+".wav") for k in ("mic", "render")}
        sizes = [inspect_wav(p, case[k]) for k, p in paths.items()]
        start = (min(n for _, n in sizes) - 192000) // 2
        if start < 0 or any(rate != 48000 for rate, _ in sizes):
            raise ValueError("geometry")
        data = np.column_stack([audio(paths[k], start, .5) for k in ("mic", "render")]).tobytes()
        for n in LENGTHS:
            ref = controls.pop((case["id"], n))
            if (ref["input_sha256"] != hashlib.sha256(data).hexdigest()
                    or ref["start"] != start or ref["scenario"] != case["scenario"]):
                raise ValueError("EV2 input changed")
            y = run(probe, data, n)
            row = dict(case=case["id"], frames=n, scenario=case["scenario"])
            for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                region = slice(200+n+a, 200+n+b)
                if deviation(y[0], y[1], y[2], region) != ref[name]["candidate"]:
                    raise ValueError("EV2 single-gap drift")
                row[name] = deviation(y[0], y[3], y[4], region)
            rows.append(row)
    if controls or len(rows) != 35:
        raise ValueError("incomplete evaluation")
    groups = []
    for n in LENGTHS:
        values = [r["total"]["delta_db"] for r in rows
                  if r["frames"] == n and r["scenario"] in
                  ("aec-farend-singletalk", "aec-farend-singletalk-movement")]
        if len(values) != 4:
            raise ValueError("far-end coverage")
        met = None not in values and max(values) <= .3 and min(values) <= -1.
        groups.append(dict(frames=n, values=values, met=bool(met)))
    return dict(met=all(g["met"] for g in groups), groups=groups, rows=rows)


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]), sys.argv[2]), allow_nan=False))
