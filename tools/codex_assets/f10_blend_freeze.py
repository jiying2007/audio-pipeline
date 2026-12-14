"""FE-F10-186. Isolate weight adaptation following one marked reference gap."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_factorial import IDS, LENGTHS, RATE, cases, deviation, groups, key, locked


def run(exe, data, n, code=0):
    p = subprocess.run([exe, str(n)], input=data, timeout=45, capture_output=True)
    if p.returncode != code or p.stderr or (code and p.stdout):
        raise ValueError("protocol")
    if code:
        return
    y = np.frombuffer(p.stdout, "=f4").reshape(4, 2, 50, 160)
    if not np.isfinite(y).all() or not np.array_equal(y[2, 1, 5:], y[3, 1, 5:]):
        raise ValueError("late frozen outputs")
    if n >= 10 and not np.array_equal(y[2], y[3]):
        raise ValueError("long gap")
    return y.astype(float)


def evaluate(probe, sanitized, dry_run):
    hashes = {key(r): r["input_sha256"] for r in locked("08",
              "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e")["stress"]["rows"]}
    prior = [{key(r): r["single"] for r in locked(batch, sha)["development"]["rows"]}
             for batch, sha in ((136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"),
                                (185, "23d8c2319a0e5b51b0a829c6154a5e843fc14bf4943a495fef17a437d74598b1"))]
    if dry_run:
        return dict(views=len(hashes))
    for exe in (probe, sanitized):
        run(exe, b"", 4, 1)
        run(exe, bytes(255999), 2, 2)
        run(exe, bytes(256001), 2, 2)
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            x = np.column_stack((mic[region, ch].reshape(400, 160),
                                 ref[region].reshape(400, 160))).astype(np.int16)
            data = x.tobytes()
            for n in LENGTHS:
                row = dict(case=case["case"], channel=ch, frames=n)
                if hashlib.sha256(data).hexdigest() != hashes.pop(key(row)):
                    raise ValueError("input")
                y = run(probe, data, n)
                if case["case"] == IDS[0] and ch == 0:
                    if not np.array_equal(y, run(sanitized, data, n)):
                        raise ValueError("build drift")
                    changed = x.copy()
                    changed[200:200+n, 160:] = 123
                    changed[201+n:] = 0
                    if not np.array_equal(y[1:, :, 0], run(probe, changed.tobytes(), n)[1:, :, 0]):
                        raise ValueError("future dependency")
                for j, name in enumerate(("past", "blend")):
                    old = prior[j].pop(key(row))
                    row[name] = {}
                    for w, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                        value = deviation(y[0, 0], y[1, 0], y[j+2, 0], slice(a, b))
                        if value != old[w]:
                            raise ValueError("normal replay")
                        row[name][w] = value
                    row[name]["frozen"] = float(np.mean((y[j+2, 1]-y[0, 1])**2))
                def change(w):
                    return row["blend"][w]["pause"]-row["past"][w]["pause"]
                row["normal_sign"] = int(np.sign(change("total")))
                row["frozen_sign"] = int(np.sign(row["blend"]["frozen"]-row["past"]["frozen"]))
                row["early_dominant"] = bool(change("early") > 9*change("late"))
                rows.append(row)
    loss = [r for r in rows if r["normal_sign"] > 0]
    if hashes or any(prior) or len(rows) != 80 or len(loss) != 17:
        raise ValueError("coverage")
    matrix = [[sum(r["normal_sign"] == i and r["frozen_sign"] == j for r in rows)
               for j in (-1, 0, 1)] for i in (-1, 0, 1)]
    return dict(met=matrix[2][2] >= 9, matrix=matrix,
                early_dominant=sum(r["early_dominant"] for r in loss),
                groups={name: groups(rows, name) for name in ("past", "blend")}, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("sanitized", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
