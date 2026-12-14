"""FE-F10-196. Isolate the pure echo control in paired error measurements."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_selective_guard import errors, evidence, inputs, measure, packed, pinned, run
from f10_selective_guard import signals, stimulus, wave


def replay(parent, root, san, job, locked):
    path = Path(job["backend"].lower()+("san" if san else ""))/"f10_stream"
    if job.get("sign"):
        m, ref, _ = signals("jump")
        x = wave(3376)[2]
        m += x
    else:
        m, ref, x = stimulus(job)
    packet = packed(m, ref)
    a, b = [run(folder/path, job["profile"], packet) for folder in (parent, root)]
    if a["shadow"].tobytes() != b["shadow"].tobytes():
        raise ValueError("shadow drift")
    old, new = [v["audio"][:, 3].copy() for v in (a, b)]
    if measure(new, x, 0, 1) != locked["score"] or measure(old, x, 0, 1) != job["out"]:
        raise ValueError("score drift")
    changed = np.any(old.view(np.uint32) != new.view(np.uint32), axis=1)
    added = b["active"] > a["active"]
    if added[0] or added.sum() != locked["added"] or np.any(changed & ~added):
        raise ValueError("unaligned replacement")
    idx = np.flatnonzero(added)
    rms = np.sqrt(np.mean(a["shadow"][idx-1]**2, axis=1))
    return np.stack([old, new]).astype(float), [
        [int(i), float(v), bool(changed[i])] for i, v in zip(idx, rms)]


def evaluate(parent, root, san, dry_run):
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    source = evidence("194.results", "9b3bdffd884ee8fabdf57061c0b7b527bcca952717d4b37d5a8deedcae6b4988")
    pinned(root, san, source)
    locked = source["development"]
    prior = evidence("159.results", "102e95db88ba6efd28e56261f8eeb68cc1c248a19fafeb665fd2618116d297c8")["development"]["rows"]
    _, jobs = inputs()
    todo = list(zip(jobs[40:], locked["rows"][40:88]))
    for r in evidence("189.results", "db0e28d8a122bb7cad4cdac236eca9fd494befdd3634b5601ac390b07a27ad05")["development"]["rows"]:
        if r["backend"] == "MDF" and r["scene"] == "jump" and r["hz"] == 3376:
            other, = [v for v in locked["rows"] if v["sign"] == 1 and v["hz"] == 3376
                      and v["backend"] == "MDF" and v["profile"] == r["profile"]]
            todo.append((dict(r, sign=1, out=r["scores"][1]), other))
    if len(todo) != 50 or len(prior) != 24:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(todo))
    with ThreadPoolExecutor(max_workers=2) as pool:
        traces = list(pool.map(lambda args: replay(parent, root, san, *args), todo))
    rows = []
    x = signals("weak")[2]
    for j, r in enumerate(prior):
        (echo, e), (mixed, m) = traces[2*j:2*j+2]
        if any(r[k] != todo[i][0][k] for i in (2*j, 2*j+1)
               for k in ("backend", "profile", "delay")):
            raise ValueError("pair order")
        scores = [measure(y-v, x, 0, 1) for y in mixed for v in echo]
        delta = [[u+v for u, v in zip(errors(s, scores[0]), r["paired_delta"])] for s in scores]
        if delta[0] != r["paired_delta"] or delta[3] != locked["pairs"][j]["paired"]:
            raise ValueError("paired drift")
        same = mixed[0, 301:].tobytes() == mixed[1, 301:].tobytes()
        levels = [v for i, v, changed in e if i >= 301 and changed]
        explained = (same and delta[1][1] == delta[3][1] and delta[2][1] == delta[0][1]
                     and bool(levels) and max(levels) <= 1)
        rows.append(dict(index=j, delta=delta, same=same, echo=e, mixed=m, explained=explained))
    failed = [r for r in rows if r["delta"][3][1] > 0]
    targets = [[v for i, v, _ in trace if i >= 301] for _, trace in traces[48:]]
    met = len(failed) == 18 and all(r["explained"] for r in failed) and all(
        v and min(v)>1 for v in targets)
    return dict(met=met, rows=rows, targets=targets)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
