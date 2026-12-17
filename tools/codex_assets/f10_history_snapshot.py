"""FE-F10-237. Rolling snapshots and three paired onset schedules."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"tests/research/f10_reference"))
from concurrent.futures import ThreadPoolExecutor
import numpy as np

from period_gap import REFERENCE, evaluate
from f10_project_weak import IDS, RATE, cases, deviation, paired, run, signals


def rows(n, sha):
    data = REFERENCE.with_name(f"FE_F10_{n}.results.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("evidence drift")
    result = json.loads(data)["development"]["rows"]
    if len(result) != 80:
        raise ValueError("coverage")
    return result


def compare(parent, probe, sanitized, dry_run):
    base = rows(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea")
    prior = rows(187, "46f7cc0873d99230b74bf3622df6e92774789e92178d39040d7014d64b1511ef")
    expected = ["c5baa3baa22111011c6f330e601c7c60d6fac88998701dd3e94668c518245d67","04ccd0f06c9d1a9b0add31936f36a881b7a4d38493d06de77b44821836687c92","47e97415a0440034055efb8f9965e415a1b3f29b9e8b50b848d71385ab5f184a"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in (parent, probe, sanitized)] != expected:
        raise ValueError("binary drift")
    if dry_run:
        return dict(views=len(base))
    result = evaluate(parent, probe, sanitized)
    accepted = True
    summary = {}
    for label in ("single", "double"):
        deltas, losses = [], []
        for i, (a, b, v) in enumerate(zip(base, prior, result["rows"])):
            if any(a[k] != b[k] or a[k] != v[k] for k in ("case", "channel", "frames")):
                raise ValueError("order drift")
            if a[label]["late"] != v[label]["late"]:
                raise ValueError("late drift")
            if label == "single" and a["frames"] >= 10 and a[label] != v[label]:
                raise ValueError("long gap drift")
            ref = a[label]["total"]["delta_db"]
            delta = v[label]["total"]["delta_db"]-ref
            deltas.append(delta)
            if b[label]["total"]["delta_db"] > ref:
                losses.append([i, delta])
        better = sum(1 for x in deltas if x < 0)
        worse = sum(1 for x in deltas if x > 0)
        groups = sum(g["met"] for g in result["groups"][label])
        summary[label] = dict(better=better, worse=worse, groups=groups, worst=max(deltas),
                              best=min(deltas), previous_losses=losses)
        accepted &= better > worse and groups == 10
    result["summary"] = summary
    result["met"] = bool(accepted)
    return result


def weak_test(base, candidate, recovery, dry_run, early):
    arms = [(p, Path(str(p)+"san")) for p in (base, candidate)]
    expected = ["bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e","60111cf082c9a48a1a83bd99c08b47fd8fbf7c27779b23464599a4d16a145f89","04ccd0f06c9d1a9b0add31936f36a881b7a4d38493d06de77b44821836687c92","47e97415a0440034055efb8f9965e415a1b3f29b9e8b50b848d71385ab5f184a"]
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
                if early:
                    times = np.arange(32000-160*n, 32000)/RATE
                    mix[200:200+n, :160] += np.rint(750*np.sin(2*np.pi*(211*times+13*times**2))).reshape(n, 160)
                if early == 2:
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
            if not np.array_equal(a[:, :190 if early == 2 else 200 if early else end], b[:, :190 if early == 2 else 200 if early else end]):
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
            diagnostic[name] = dict(max_abs=float(drift.max()), beyond=int(np.sum(drift > bound)), frames=int(np.any(drift > bound, axis=1).sum()))
        return dict(key=list(key), rounding=diagnostic, mix=hashlib.sha256(mix).hexdigest(),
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
    for name in ("parent", "base", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    result = compare(args.parent, args.candidate, Path(str(args.candidate)+"san"), args.dry_run)
    tests = {}
    for early, n, sha in [(2, 234, "57cb7c086e401ef4643c6b47c7f374e3a2d383e1693dd2a24e68df638289b0ad"),
                          (False, 229, "7373edb2ced226094e03fe7665f3238b38b499d71a40702ce0ed757726501647"),
                          (True, 231, "cdd8190e6c03ccaa93b2c5fc7a199cadc673af574949a6eb8957c52e294dc2d2")]:
        raw = REFERENCE.with_name(f"FE_F10_{n}.results.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("anchor drift")
        previous = json.loads(raw)["development"]
        anchor = previous if early else previous["weak"]
        test = weak_test(args.base, args.candidate, result, args.dry_run, early)
        if not args.dry_run:
            if len(anchor["rows"]) != 48 or any(
                    r[k] != a[k] for r, a in zip(test["rows"], anchor["rows"])
                    for k in ("key", "baseline", "mix")):
                raise ValueError("onset order, score or input drift")
        tests["pre" if early == 2 else "early" if early else "weak"] = test
    print(json.dumps(dict(recovery=result, **tests,
                          met=bool(result.get("met") and all(t["met"] for t in tests.values()))),
                     allow_nan=False))
