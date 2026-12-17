"""FE-F10-234. Test speech already present before either reference gap."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_reference_gain import IDS, RATE, REFERENCE, cases, deviation, paired, rows, run, signals


def weak_test(base, candidate, recovery, dry_run):
    arms = [(p, Path(str(p)+"san")) for p in (base, candidate)]
    expected = ["bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e","60111cf082c9a48a1a83bd99c08b47fd8fbf7c27779b23464599a4d16a145f89","e8835def81cd33a2ba00bfa32cd5d86eb9fe3492fba789223d5a394492b098fa","de629db27949bb3ee6d4aeb0cd6c9ff0707880736cb5e265018df7436baa7fd9"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != expected:
        raise ValueError("arm drift")
    anchors = [rows(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"), recovery.get("rows", [])]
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
                old = recovery["weak"][len(jobs)]
                if list(key) != old["key"] or hashlib.sha256(mix.astype(np.int16).tobytes()).hexdigest() != old["mix"]:
                    raise ValueError("recovery input drift")
                times = np.arange(32000-160*n, 32000+800)/RATE
                chirp = np.rint(.25*(3000*np.sin(2*np.pi*(211*times+13*times**2))))
                if not np.array_equal(chirp[-800:], weak.ravel()):
                    raise ValueError("phase mismatch")
                mix[200:200+n, :160] += chirp[:-800].reshape(n, 160)
                if hashlib.sha256(mix.astype(np.int16).tobytes()).hexdigest() != recovery["early"][len(jobs)]["mix"]:
                    raise ValueError("early onset input drift")
                pre = np.arange(32000-160*(n+10), 32000-160*n)/RATE
                mix[190:200, :160] += np.rint(750*np.sin(2*np.pi*(211*pre+13*pre**2))).reshape(10, 160)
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
            if not np.array_equal(a[:, :190], b[:, :190]):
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
        diagnostic = {}
        for name, arm in (("single", 2), ("double", 4)):
            a, b = [v[arm, end:end+5] for v in records[0][:2]]
            u, v = [v[arm, end:end+5] for v in records[1][:2]]
            drift = np.abs((v-u)-(b-a))
            bound = np.spacing(np.abs(np.stack((u, v))).astype("=f4")).astype(float).sum(0)
            diagnostic[name] = dict(max_abs=float(drift.max()), beyond=int(np.sum(drift > bound)),
                                    frames=int(np.any(drift > bound, axis=1).sum()))
        return dict(key=key, rounding=diagnostic, mix=hashlib.sha256(mix).hexdigest(),
                    baseline=records[0][2], candidate=records[1][2])

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(trial, jobs))
    summary = {}
    for label in ("single", "double"):
        changes = [v["candidate"][label]["error"]-v["baseline"][label]["error"] for v in results]
        summary[label] = dict(worse=sum(d>0 for d in changes), better=sum(d<0 for d in changes),
                              worst=max(changes), index=int(np.argmax(changes)))
        for field in ("beyond", "frames"):
            summary[label][field] = sum(v["rounding"][label][field] for v in results)
        summary[label]["affected"] = sum(v["rounding"][label]["beyond"] > 0 for v in results)
    return dict(met=not any(v["beyond"] for v in summary.values()),
                strict=not any(v["worse"] for v in summary.values()), summary=summary, rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    data = REFERENCE.with_name("FE_F10_232.results.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != "b3727e9ce1ced83a70b4258b3755ae54e68b0504ea83e2aad002b58a32764a2c":
        raise ValueError("reference-only anchor")
    frozen = json.loads(data)["development"]
    anchors = dict(rows=frozen["recovery"]["rows"], weak=frozen["weak"]["rows"], early=frozen["early"]["rows"])
    print(json.dumps(weak_test(args.base, args.candidate, anchors, args.dry_run), allow_nan=False))
