"""FE-F10-203. Stress fixed blending on new references and an extra echo path."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_fraction_guard import compare, evidence, extension, measure, packed, pinned, run, wave


def trial(parent, root, san, job):
    backend, profile, case = job
    path = Path(backend.lower()+("san" if san else ""))/"f10_stream"
    seed = (20301, 20302, 1212)[case]
    ref = np.random.RandomState(seed).randint(-9000, 9001, 64000)
    echo = ref/4
    echo[32000:] = echo[31999:-1].copy()
    if case == 2:
        echo[47:] += ref[:-47]/8
    echo = np.rint(echo)
    x = wave(3376)[2]
    traces = []
    for sign in (0, 1, -1):
        data = packed(echo+sign*x, ref)
        a, b = [run(folder/path, profile, data) for folder in (parent, root)]
        if (a["audio"][:, :3].tobytes() != b["audio"][:, :3].tobytes()
                or a["shadow"].tobytes() != b["shadow"].tobytes()):
            raise ValueError("upstream drift")
        normal, old, new = [measure(y, sign*x, 0, 1) for y in
                            (a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3])]
        scene = "weak" if sign else "echo"
        row = dict(sign=sign, before=compare(scene, normal, old), after=compare(scene, normal, new),
                   normal=normal, baseline=old, score=new, extra=int(np.sum(b["active"]>a["active"])))
        traces.append((row, np.stack([a["audio"][:, 3], b["audio"][:, 3]]).astype(float)))
    # All three conditions are extensions, including index zero.
    result = extension(case+1, (3376,), traces)
    return dict(backend=backend, profile=profile, seed=seed, second_path=case == 2, **result)


def evaluate(parent, root, san, dry_run):
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    locked = evidence("201.results", "d98ee5bcd8df25e78da933daa306c53309db87a4c3ae37b9a1e0e54b3f638724")
    pinned(root, san, locked)
    if not locked["development"]["met"]:
        raise ValueError("candidate not qualified")
    jobs = [(b, p, i) for b in ("MDF", "NLMS") for p in ("call", "assistant") for i in range(3)]
    if dry_run:
        return dict(jobs=len(jobs))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda job: trial(parent, root, san, job), jobs))
    views = [v for r in results for v in r["rows"]]
    gains = sum(v["after"] and not v["before"] for v in views)
    losses = sum(v["before"] and not v["after"] for v in views)
    local = sum(max(v["mixed"]+v["paired"]) > 0 for v in views)
    echoes = sum(not r["echo"]["after"] or max(r["power"]) > 0 for r in results)
    return dict(met=bool(gains and not (losses or local or echoes)), gains=gains,
                losses=losses, local=int(local), echoes=int(echoes), results=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
