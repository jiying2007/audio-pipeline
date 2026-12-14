"""FE-F10-199. One-factor jump generalization checks on held-back development inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_selective_guard import compare, errors, evidence, measure, packed, pinned, run, signals, wave


CASES = [(3376, 1, .25), (2900, 1, .25), (4100, 1, .25),
         (3376, 83, .25), (3376, 241, .25), (3376, 1, .31), (3376, 1, .19)]


def test_pair(paths, anchors, job):
    backend, profile, index = job
    hz, delay, gain = CASES[index]
    original, ref, zero = signals("jump")
    echo = np.rint(gain*ref)
    echo[32000:] = echo[32000-delay:-delay].copy()
    if index == 0 and not np.array_equal(original, echo):
        raise ValueError("anchor signal")
    x = wave(hz)[2]
    def replay(target):
        data = packed(echo+target, ref)
        return [run(path, profile, data) for path in paths]
    controls = replay(zero)
    def scores(pair, target):
        a, b = pair
        if a["audio"][:, :3].tobytes() != b["audio"][:, :3].tobytes():
            raise ValueError("upstream")
        return [measure(v, target, 0, 1) for v in
                (a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3])]
    base, old, new = scores(controls, zero)
    echo_ok = compare("echo", base, new) and all(
        new[w]["power"] <= old[w]["power"] for w in ("onset", "late"))
    rows = []
    for sign in (1, -1):
        target = sign*x
        pair = replay(target)
        if any(a[:200].tobytes() != b[:200].tobytes() for a, b in zip(pair, controls)):
            raise ValueError("prefix")
        normal, prior, out = scores(pair, target)
        if not index and anchors[backend, profile, sign] != out:
            raise ValueError("anchor score")
        response = [measure(a["audio"][:, 3].astype(float)-b["audio"][:, 3].astype(float),
                            target, 0, 1) for a, b in zip(pair, controls)]
        rows.append(dict(sign=sign, before=compare("weak", normal, prior),
                         after=compare("weak", normal, out), mixed=errors(out, prior),
                         paired=errors(response[1], response[0]), scores=[normal, prior, out]))
    return dict(backend=backend, profile=profile, case=index, echo_ok=echo_ok,
                echo=[base, old, new], rows=rows)


def evaluate(parent, root, san, dry_run):
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    locked = evidence("197.results", "ad8e79808a76b6a87c36450c97fb25454a8ab84bcd4c70e33734a72772f9f496")
    pinned(root, san, locked)
    anchors = {(r["backend"], r["profile"], r["sign"]): r["score"]
               for r in locked["development"]["rows"] if r["sign"] and r["hz"] == 3376}
    if len(anchors) != 8 or not locked["development"]["met"]:
        raise ValueError("unqualified anchor")
    jobs = [(b, p, i) for b in ("MDF", "NLMS") for p in ("call", "assistant")
            for i in range(len(CASES))]
    if dry_run:
        return dict(jobs=len(jobs))
    def execute(job):
        path = Path(job[0].lower()+("san" if san else ""))/"f10_stream"
        return test_pair([parent/path, root/path], anchors, job)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(execute, jobs))
    views = [r for item in results if item["case"] for r in item["rows"]]
    recovered = sum(r["after"] and not r["before"] for r in views)
    losses = sum(r["before"] and not r["after"] for item in results for r in item["rows"])
    local = sum(max(r["mixed"]+r["paired"])>0 for r in views)
    met = bool(recovered > 0 and losses == 0 and local == 0 and all(item["echo_ok"] for item in results))
    return dict(met=met, recovered=recovered, losses=losses, local_failures=int(local),
                cases=CASES, results=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
