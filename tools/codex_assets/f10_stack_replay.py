"""FE-F10-221. Replay historical streams through the unmodified stack experiment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from f10_quantum_guard import evidence, inputs, measure, packed, signals, stimulus, wave
from f10_stack_guard import run


def evaluate(parent, root, dry_run):
    hashes = evidence("220.results", "febfe18026ae3e15b0bbb7ca76a89f6e712e6f6868823fe68a91cf895514a4cd")["development"]["binaries"]
    old = evidence("210.results", "e1f0ce45ea0b4ec7569f5809af712b69b40780ae1c2621c2c8a16908b472c398")["development"]["rows"]
    _, jobs = inputs()
    for r in evidence("190.results", "ff3efb6ccfbbbd3348d7d3ff20c7c9295c81d260581524399f815d43737343eb")["development"]["rows"]:
        jobs.extend(dict(backend=r["backend"], profile=r["profile"], hz=r["hz"],
                         sign=s, scene="weak") for s in (1, -1))
    if len(jobs) != 128 or len(old) != 128 or len(hashes) != 8:
        raise ValueError("coverage")
    programs = {}
    for backend in ("MDF", "NLMS"):
        paths = []
        for base, batch in ((parent, "208"), (root, "220")):
            for suffix in ("", "san"):
                path = base/(backend.lower()+suffix)/"f10_stream"
                expected, = [v for k, v in hashes.items() if "/ap"+batch+"." in k
                             and Path(k).parent.name == path.parent.name]
                if sha256(path.read_bytes()).hexdigest() != expected:
                    raise ValueError("binary drift")
                paths.append(path)
        programs[backend] = paths
    if dry_run:
        return dict(count=len(jobs))

    def trial(job):
        i, r = job
        if r.get("sign"):
            echo, ref, _ = signals("jump")
            x = r["sign"]*wave(r["hz"])[2]
            mic = echo+x
        else:
            mic, ref, x = stimulus(r)
        data = packed(mic, ref)
        backend, profile = r["backend"], r["profile"]
        base, *others = programs[backend]
        control = run(base, profile, data)
        if any(run(p, profile, data) != control for p in others):
            raise ValueError(("trace drift", i))
        frames = np.frombuffer(control, dtype=[("audio", "=f4", (4, 160)),
                                               ("pending", "=f8", 160), ("flag", "=f8")])
        if len(frames) != 400 or measure(frames["audio"][:, 3], x, 0, 1) != old[i]["score"]:
            raise ValueError(("historical score", i))
        power = (frames["audio"][:, :2].astype(float)**2).cumsum(axis=2)[:, :, -1]
        limited = np.flatnonzero(power[:, 1] > power[:, 0]*10**.03)
        return dict(index=i, backend=backend, profile=profile, limited=len(limited),
                    first=int(limited[0]) if len(limited) else None,
                    input=sha256(data).hexdigest(), output=sha256(control).hexdigest())

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(trial, enumerate(jobs)))
    groups = {}
    for r in rows:
        key = r["backend"]+"-"+r["profile"]
        counts = groups.setdefault(key, [0, 0])
        counts[0] += r["limited"]
        counts[1] += 400-r["limited"]
    return dict(met=len(groups) == 4 and all(min(v)>0 for v in groups.values()),
                groups=groups, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
