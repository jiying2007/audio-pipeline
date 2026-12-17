"""FE-F10-204. Frozen public speech evaluation, no optimization."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_public_jump import evidence, measure, packed, pinned, recordings, run, signals


def replay(paths, key, x):
    backend, profile, jump = key
    echo, ref, _ = signals("jump" if jump else "echo")
    packet = packed(echo+x, ref)
    a, b = [run(path/backend.lower()/"f10_stream", profile, packet) for path in paths]
    if (a["audio"][:, :3].tobytes() != b["audio"][:, :3].tobytes()
            or a["shadow"].tobytes() != b["shadow"].tobytes()):
        raise ValueError("upstream drift")
    return tuple(y.astype(float) for y in (a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3]))


def score(paths, echoes, data, r, jump, locked):
    key = r["backend"], r["profile"], jump
    x = np.pad(np.rint(r["peak"]*data[r["corpus"], r["clip"]]), (32000, 0))
    normal, old, new = replay(paths, key, x)
    e, f = echoes[key]
    scores = [measure(y, x, 0, 1) for y in (normal, old, new, old-e, new-f)]
    values, change = [], []
    for i, w in enumerate(("onset", "late")):
        a, b, c, d, g = (s[w] for s in scores)
        prev = locked["values"][4*i:4*i+4]
        if "relative_error" not in a:
            if prev != [None]*4:
                raise ValueError("undefined target")
            values.extend(prev)
            change.extend([None]*2)
            continue
        if [b[k]-a[k] for k in ("relative_error", "projection")] != prev[:2]:
            raise ValueError("normal comparison drift")
        mixed = c["relative_error"]-b["relative_error"]
        paired = g["relative_error"]-d["relative_error"]
        change.extend([mixed, paired])
        values.extend([c["relative_error"]-a["relative_error"], c["projection"]-a["projection"],
                       prev[2]+mixed, prev[3]+paired])
    valid = None not in values
    original = valid and max(values[0], values[4]) <= 0 and (r["peak"] != 750 or values[5] >= .03)
    local = valid and max(values[2:4]+values[6:]) <= 0
    return dict(jump=jump, weak=r["peak"] == 750, valid=valid, values=values, change=change,
                before=locked["original"], after=bool(original), before_joint=locked["met"],
                joint=bool(original and local), regression=bool(valid and max(change)>0))


def evaluate(parent, root, ami, p808, arrays, dry_run):
    pinned(parent, False, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, False, evidence("201.results", "d98ee5bcd8df25e78da933daa306c53309db87a4c3ae37b9a1e0e54b3f638724"))
    if not evidence("203.results", "cb8a8f85c0029ee96b6095467cb23638fe77cfb93a7396e43faa4019ef630234")["development"]["met"]:
        raise ValueError("development gate")
    old = evidence("162.results", "1c2569f0c236c0f2c01a70419d516027029486058ebf887b81704672c6722a40")["evaluation"]
    records = evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")["evaluation"]["rows"]
    data = recordings(ami, p808, arrays)
    jobs = [(r, jump, old["rows"][2*i+int(jump)]) for i, r in enumerate(records)
            for jump in (False, True)]
    if len(jobs) != 352 or len(data) != 22 or any(j != v["jump"] for _, j, v in jobs):
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs), inputs=len(data))
    paths = parent, root
    controls, echoes = [], {}
    for r in old["controls"]:
        key = tuple(r["key"])
        x = np.zeros(64000)
        _, a, b = replay(paths, key, x)
        if measure(a, x, 0, 1) != r["score"]:
            raise ValueError("control drift")
        echoes[key] = a, b
        out = measure(b, x, 0, 1)
        controls.append(dict(key=key, score=out, met=bool(all(
            out[w]["power"] <= r["score"][w]["power"] for w in out))))
    if len(echoes) != 8:
        raise ValueError("controls")
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda job: score(paths, echoes, data, *job), jobs))
    losses = sum(v["before"] and not v["after"] for v in rows)
    gains = sum(v["after"] and not v["before"] for v in rows)
    count = sum(v["regression"] for v in rows)
    safe = all(c["met"] for c in controls)
    return dict(met=safe and all(v["joint"] for v in rows),
                hypothesis=bool(safe and gains and not (losses or count)), gains=gains,
                losses=losses, regressions=count, controls=controls, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root", "ami", "p808", "arrays"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
