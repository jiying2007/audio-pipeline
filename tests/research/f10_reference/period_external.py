"""Validation-only paired period repair on locked EV2 inputs."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from gap_external import ROOT, LENGTHS, audio, deviation, inspect_wav, load_lock, sha256_file
from repeat_gap import run


def evaluate(folder, parent, probe):
    docs = ROOT / "docs/research/frontend-evolution-v1"
    lock = ROOT / "validation/hosted_aec.datasets.lock.json"
    original = json.loads((docs / "FE_F10_15.results.json").read_text())["external"]
    previous = json.loads((docs / "FE_F10_106.results.json").read_text())
    candidate = json.loads((docs / "FE_F10_107.results.json").read_text())
    if (sha256_file(lock) != previous["sha256"][str(lock.relative_to(ROOT))]
            or sha256_file(parent) != previous["executable_sha256"]
            or sha256_file(probe) != candidate["executable_sha256"]):
        raise ValueError("input or executable identity")
    controls = [{(r["case"], r["frames"]): r for r in result["rows"]}
                for result in (original, previous["evaluation"])]
    rows = []
    for case in load_lock(lock)["cases"]:
        paths = {k: folder / "cases" / case["id"] / (k+".wav") for k in ("mic", "render")}
        sizes = [inspect_wav(p, case[k]) for k, p in paths.items()]
        start = (min(n for _, n in sizes) - 192000) // 2
        if start < 0 or any(rate != 48000 for rate, _ in sizes):
            raise ValueError("geometry")
        data = np.column_stack([audio(paths[k], start, .5) for k in ("mic", "render")]).tobytes()
        for n in LENGTHS:
            a, b = [index.pop((case["id"], n)) for index in controls]
            if hashlib.sha256(data).hexdigest() != a["input_sha256"]:
                raise ValueError("EV2 view changed")
            old, y = run(parent, data, n), run(probe, data, n)
            end = 200+n
            if (not np.array_equal(old[[0, 1, 3]], y[[0, 1, 3]])
                    or not np.array_equal(old[2, :end], y[2, :end])
                    or not np.array_equal(old[4, :199], y[4, :199])):
                raise ValueError("control drift")
            row = dict(case=case["id"], frames=n, scenario=case["scenario"])
            for label, i in (("single", 1), ("double", 3)):
                row[label] = {}
                for name, left, right in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                    window = slice(end+left, end+right)
                    expected = a[name]["candidate"] if i == 1 else b[name]
                    if deviation(*old[[0, i, i+1]], window) != expected:
                        raise ValueError("prior score drift")
                    row[label][name] = deviation(*y[[0, i, i+1]], window)
            rows.append(row)
    if any(controls) or len(rows) != 35:
        raise ValueError("incomplete coverage")
    groups = []
    for label in ("single", "double"):
        for n in LENGTHS:
            values = [r[label]["total"]["delta_db"] for r in rows
                      if r["frames"] == n and r["scenario"] in
                      ("aec-farend-singletalk", "aec-farend-singletalk-movement")]
            if len(values) != 4:
                raise ValueError("far-end coverage")
            met = None not in values and max(values) <= .3 and min(values) <= -1
            groups.append(dict(schedule=label, frames=n, values=values, met=bool(met)))
    return dict(met=all(g["met"] for g in groups), groups=groups, rows=rows)


if __name__ == "__main__":
    print(json.dumps(evaluate(*(Path(p) for p in sys.argv[1:])), allow_nan=False))
