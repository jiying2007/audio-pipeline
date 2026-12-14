"""Validation-only historical EV2 replay. No parameter selection."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from gap_external import ROOT, LENGTHS, audio, deviation, inspect_wav, load_lock, sha256_file
from repeat_gap import run


def frozen(number, pin):
    path = ROOT / "docs/research/frontend-evolution-v1" / f"FE_F10_{number}.results.json"
    if sha256_file(path) != pin:
        raise ValueError("evidence pin")
    return json.loads(path.read_text())


def evaluate(base, candidate, folder, pin, dry_run):
    probe = frozen(407, pin)
    san = Path(str(candidate)+"san")
    if [sha256_file(exe) for exe in (base, candidate, san)] != probe["hashes"]:
        raise ValueError("program drift")
    lock = ROOT / "validation/hosted_aec.datasets.lock.json"
    if sha256_file(lock) != "5e8727eb88fffa4a1dc774cb64fb070fc09a8249c8382a5fe4f30cb04e6aeffc":
        raise ValueError("lock drift")
    original = frozen(15, "d6472de9c0a7d750a94a26d51ce68e21b435ebcca48e3fbd4feb84661621fe4a")["external"]
    history = frozen(137, "c38ad3878478b5f5d967c46db6bb04993851aa028628bc6d7f6431ff932a4966")["evaluation"]
    inputs, anchors = [{(r["case"], r["frames"]): r for r in source["rows"]}
                       for source in (original, history)]
    jobs = []
    for case in load_lock(lock)["cases"]:
        paths = {k: folder / "cases" / case["id"] / (k+".wav") for k in ("mic", "render")}
        sizes = [inspect_wav(p, case[k]) for k, p in paths.items()]
        start = (min(n for _, n in sizes)-192000)//2
        if start < 0 or any(rate != 48000 for rate, _ in sizes):
            raise ValueError("geometry")
        data = np.column_stack([audio(paths[k], start, .5) for k in ("mic", "render")]).tobytes()
        for n in LENGTHS:
            key = case["id"], n
            anchor = anchors.pop(key)
            if (sha256(data).hexdigest() != inputs.pop(key)["input_sha256"]
                    or case["scenario"] != anchor["scenario"]):
                raise ValueError("view drift")
            jobs.append((anchor, data))
    if inputs or anchors or len(jobs) != 35:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs))

    def trial(job):
        anchor, data = job
        n = anchor["frames"]
        end = 200+n
        a, b, check = [run(exe, data, n) for exe in (base, candidate, san)]
        if check.tobytes() != b.tobytes():
            raise ValueError("sanitizer")
        if (not np.array_equal(a[[0, 1, 3]], b[[0, 1, 3]])
                or not np.array_equal(a[2, :end], b[2, :end])
                or not np.array_equal(a[4, :199], b[4, :199])
                or not np.array_equal(a[:, end+5:], b[:, end+5:])):
            raise ValueError("control drift")
        row = {k: anchor[k] for k in ("case", "frames", "scenario")}
        for label, i in (("single", 1), ("double", 3)):
            row[label] = {}
            for name, left, right in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                region = slice(end+left, end+right)
                if deviation(*a[[0, i, i+1]], region) != anchor[label][name]:
                    raise ValueError("137 score")
                row[label][name] = deviation(*b[[0, i, i+1]], region)
            row[label]["changed"] = int(np.count_nonzero(a[i+1] != b[i+1]))
        return row

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs))
    groups = []
    for label in ("single", "double"):
        for n in LENGTHS:
            values = [r[label]["total"]["delta_db"] for r in rows if r["frames"] == n
                      and r["scenario"] in ("aec-farend-singletalk", "aec-farend-singletalk-movement")]
            if len(values) != 4:
                raise ValueError("far-end coverage")
            met = None not in values and max(values) <= .3 and min(values) <= -1
            groups.append(dict(schedule=label, frames=n, values=values, met=bool(met)))
    return dict(met=all(g["met"] for g in groups), groups=groups, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate", "folder"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
