"""FE-F10-224. Paired weak injection when the render reference returns."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_project_output import REFERENCE, rows
from isolate import signals
from repeat_gap import IDS, RATE, cases, deviation, run


def paired(y, x):
    energy = np.sum(x*x)
    return dict(error=float(np.sum((y-x)**2)/energy), projection=float(np.sum(y*x)/energy))


def evaluate(base, candidate, dry_run):
    arms = [(p, Path(str(p)+"san")) for p in (base, candidate)]
    expected = ["bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e","60111cf082c9a48a1a83bd99c08b47fd8fbf7c27779b23464599a4d16a145f89","f57019a1dab56c8338c4743d928d004cdf4583caffd32a5d0d3d612e538b81cd","0c166caf4b0f34fcd45f723fc767c705f01c0d841ac136fc0074e5ba32e31f4f"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != expected:
        raise ValueError("arm drift")
    anchors = [rows(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"), rows(223, "1ee16696f00611202b1c933b4270eaa0f99318309e45169472bb7946cf939eec")]
    data = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())
    keys = {(r["case"], r["channel"], r["frames"]): r["input_sha256"] for r in data["stress"]["rows"]}
    weak = signals("weak")[2][32000:32800].reshape(5, 160)
    x = weak/32768.
    jobs = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            original = np.column_stack((mic[region, ch].reshape(-1, 160),
                                        ref[region].reshape(-1, 160))).astype(np.int16)
            raw = original.tobytes()
            for n in (1, 2, 3):
                key = (case["case"], ch, n)
                if hashlib.sha256(raw).hexdigest() != keys[key]:
                    raise ValueError("original input")
                mix = original.astype(float)
                mix[200+n:205+n, :160] += weak
                if not np.array_equal(mix, mix.astype(np.int16)):
                    raise ValueError("PCM range")
                jobs.append((key, raw, mix.astype(np.int16).tobytes()))
    if len(jobs) != 48:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(jobs))

    def trial(job):
        key, raw, mix = job
        case, ch, n = key
        end = 200+n
        records = []
        for programs, anchor in zip(arms, anchors):
            frozen, = [r for r in anchor if (r["case"], r["channel"], r["frames"]) == key]
            a, b = [run(programs[0], buf, n) for buf in (raw, mix)]
            if not np.array_equal(a[:, :end], b[:, :end]):
                raise ValueError("prefix")
            if case == IDS[0] and ch == 0:
                for buf, result in ((raw, a), (mix, b)):
                    if run(programs[1], buf, n).tobytes() != result.tobytes():
                        raise ValueError("sanitizer")
            scores = {}
            for label, arm in (("single", 2), ("double", 4)):
                for name, lo, hi in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                    score = deviation(a[0], a[arm-1], a[arm], slice(end+lo, end+hi))
                    if score != frozen[label][name]:
                        raise ValueError("anchor score")
                scores[label] = paired(b[arm, end:end+5]-a[arm, end:end+5], x)
            records.append((a, b, scores))
        for old, new in zip(records[0][:2], records[1][:2]):
            if (not np.array_equal(old[[0, 1, 3]], new[[0, 1, 3]])
                    or not np.array_equal(old[:, end+5:end+50], new[:, end+5:end+50])):
                raise ValueError("control or late drift")
        return dict(key=key, mix=hashlib.sha256(mix).hexdigest(),
                    baseline=records[0][2], candidate=records[1][2])

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(trial, jobs))
    summary = {}
    for label in ("single", "double"):
        changes = [v["candidate"][label]["error"]-v["baseline"][label]["error"] for v in results]
        summary[label] = dict(worse=sum(d>0 for d in changes), better=sum(d<0 for d in changes),
                              worst=max(changes), index=int(np.argmax(changes)))
    return dict(met=not any(v["worse"] for v in summary.values()), summary=summary, rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
