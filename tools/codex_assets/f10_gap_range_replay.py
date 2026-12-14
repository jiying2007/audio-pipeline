"""FE-F10-392. Measure changed first-return gates and matched controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read


def evaluate(base, stream, candidate, pin, dry_run):
    programs = [base, stream, candidate, Path(str(candidate)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9f703cea97aa9933dac64ff100a7e6f58853ac2e501cc93e6bb9cac8b1b7fe47", "113030e47f61a1165a4433e1bd4ec5166a62e8898330601e1a61c01d0da36a57", "3e7c911d2b36d8f433a2ed1e1d4861728a011f3c35cd5b20bb32832cdbb60ab6"]:
        raise ValueError("program drift")
    events = read(391, pin)["rows"]
    stress = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    history = {(int(p), tuple(r["key"])): r for p, level in stress.items() for r in level["rows"]}
    selected = [r for r in events if r["percent"] != 100 and (
        r["single"]["active"] != r["single"]["prior"] or r["key"][::2] == [3, 1])]
    jobs = list(inputs(selected))
    if len(jobs) != 10 or sum(not r["single"]["active"] for r in selected) != 4:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(jobs))

    def trial(job):
        row, clean, mix, x = job
        n = row["key"][2]
        end = 200+n
        prior = history[row["percent"], tuple(row["key"])]
        expected = [e[:] for e in prior["events"]]
        expected[0][-1] = int(row["single"]["active"])
        if bool(prior["events"][0][-1]) != row["single"]["prior"]:
            raise ValueError("gate prior")

        def render(data, tag):
            if digest(data) != prior[tag]:
                raise ValueError("source")
            trials = [subprocess.run([exe, str(n)], input=data, capture_output=True,
                                     check=True, timeout=15) for exe in programs]
            a, b, c, san = trials
            if a.stderr or b.stderr or c.stdout != san.stdout or c.stderr != san.stderr:
                raise ValueError("sanitizer")
            actual = []
            for line in c.stderr.decode("ascii").splitlines():
                arm, frame, value, repeated, active = line.split()
                actual.append([int(arm), int(frame), int(repeated), float.fromhex(value), int(active)])
            if actual != expected:
                raise ValueError(("events", actual, expected))
            y, z, out = [np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160).astype(float)
                         for p in (a, b, c)]
            if not np.isfinite([y, z, out]).all() or not np.array_equal(y, z):
                raise ValueError("inactive arm")
            changed = np.flatnonzero(out[2] != z[2])-end*160
            if (not np.array_equal(out[[0, 1, 3, 4]], z[[0, 1, 3, 4]])
                    or np.any((changed < 448) | (changed >= 640))
                    or bool(len(changed)) != row["single"]["active"]):
                raise ValueError("window")
            return y, out

        a, b = render(clean, "clean")
        u, v = render(mix, "mix")
        if not np.array_equal(b[:, :160], v[:, :160]):
            raise ValueError("prefix")
        db, new = [deviation(y[0], y[1], y[2], slice(end, end+50))["delta_db"] for y in (a, b)]
        w = slice(end, end+5)
        before = u[2, w]-a[2, w]
        after = v[2, w]-b[2, w]
        if db != prior["single"]["base"] or paired(before, x) != prior["single"]["baseline"]:
            raise ValueError("score")
        bound = np.spacing(np.abs(np.stack((v[2, w], b[2, w]))).astype("=f4")).astype(float).sum(0)
        return dict(key=row["key"], percent=row["percent"], active=row["single"]["active"],
                    target=row["target"], base=db, candidate=new, recovery_delta=new-db,
                    weak_delta=paired(after, x)["error"]-paired(before, x)["error"],
                    beyond=int((np.abs(after-before) > bound).sum()),
                    changed=int(np.count_nonzero(after-before)))

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs))
    return dict(rows=rows, subset_ok=all(bool(r["candidate"] < r["base"] if r["target"]
                else r["candidate"] <= r["base"]) and r["weak_delta"] <= 0
                and not r["beyond"] for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "stream", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
