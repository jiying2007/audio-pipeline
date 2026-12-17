"""FE-F10-17. Separate slow and fast noise floor adaptation effects."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from pre_gain import ROW, signal, compare
from vad_trace import OLD

ARMS = ("slow", "fast", "hold")


def negative(seed, tone):
    t = np.arange(128000)/16000
    x = np.random.RandomState(seed).normal(size=t.size)
    if tone:
        x = 80*x + (t >= 2)*750*np.sin(2*np.pi*320*t)
    else:
        x *= np.where(t >= 2, 400, 80)
    if np.max(abs(x)) >= 32767:
        raise ValueError("overflow")
    return np.rint(x).astype("=i2").tobytes()


def audit(b, v, arm):
    if not np.array_equal(v[:-1, 4], v[1:, 0]):
        raise ValueError("state discontinuity")
    changed = np.flatnonzero(b[:, 4] != v[:, 4])
    if not len(changed):
        if not np.array_equal(v, b):
            raise ValueError("unexplained VAD drift")
        return None
    i = int(changed[0])
    if (not np.array_equal(v[:i+1, :4], b[:i+1, :4])
            or v[i, 4] != b[i, 0] or b[i, 4] <= b[i, 0]):
        raise ValueError("first change was not an upward update")
    slow = b[i, 2] < np.float32(.35)
    if (slow == (arm == "fast") or (arm == "hold" and
                                    (not b[i, 1] or b[i, 5] >= 8))):
        raise ValueError("wrong gate")
    return i


def observe(folder, profile, pcm):
    args = [profile, "on"]
    p = subprocess.run([folder/"f10_floor", *args], input=pcm, check=True, capture_output=True)
    if p.stdout != subprocess.check_output([folder/"f10_pre", *args], input=pcm):
        raise ValueError("primary chain changed")
    rows = np.frombuffer(p.stdout, ROW).reshape(800)
    trace = np.frombuffer(p.stderr, np.float64).reshape(800, 4, 6)
    if (not np.isfinite(trace).all() or not np.isin(trace[:, :, 3], [0, 1]).all()
            or not np.array_equal(rows["metrics"][:, 2:4], trace[:, 0, 3:1:-1])):
        raise ValueError("invalid primary trace")
    return trace, hashlib.sha256(rows["pcm"].tobytes()).hexdigest()


def evaluate(mdf, nlms):
    old = json.loads(OLD.read_text())["vad"]["results"]
    if len(old) != 64:
        raise ValueError("missing development cases")
    rows = []
    for r in old:
        folder = {"MDF": mdf, "NLMS": nlms}[r["backend"]]
        cache = (folder/"CMakeCache.txt").read_text().splitlines()
        if "AP_AEC_BACKEND:STRING="+r["backend"] not in cache or "AP_NS_ESTIMATOR:STRING=EMA" not in cache:
            raise ValueError("wrong backend")
        pcm, y = signal(r["seed"], r["amplitude"], r["noise"])
        if hashlib.sha256(pcm).hexdigest() != r["input_sha256"]:
            raise ValueError("changed input")
        inputs = [(r["noise"], pcm, y)]
        if r["amplitude"] == 750 and r["noise"] == "low":
            inputs += [("step", negative(r["seed"], False), None),
                       ("tone", negative(r["seed"], True), None)]
        for name, data, labels in inputs:
            trace, digest = observe(folder, r["profile"], data)
            b = trace[:, 0]
            base = b[:, 3].astype(bool)
            row = dict(seed=r["seed"], backend=r["backend"], profile=r["profile"],
                       scene=name, amplitude=r["amplitude"] if labels is not None else None,
                       input_sha256=hashlib.sha256(data).hexdigest(), pcm_sha256=digest)
            if labels is not None and digest != r["pcm_sha256"]:
                raise ValueError("output mismatch")
            for j, arm in enumerate(ARMS, 1):
                v = trace[:, j]
                hit = v[:, 3].astype(bool)
                metrics = dict(first_change=audit(b, v, arm), base_floor=float(np.median(b[:, 0])),
                               floor=float(np.median(v[:, 0])))
                if labels is None:
                    metrics.update(base=int(base.sum()), active=int(hit.sum()),
                                   base_end=int(base[-100:].sum()), end=int(hit[-100:].sum()),
                                   met=bool(hit.sum() <= base.sum() and hit[-100:].sum() <= base[-100:].sum()))
                else:
                    s = compare(labels, base, hit)
                    before, after = s.pop("off"), s.pop("on")
                    if before != r["pre"]:
                        raise ValueError("score mismatch")
                    metrics.update(s, before=before, after=after,
                                   met=after["f1"] >= .8 and after["recall"] >= max(.6, before["recall"])
                                   and after["false_positive_rate"] <= min(.4, before["false_positive_rate"]))
                row[arm] = metrics
            rows.append(row)
    if len(rows) != 80:
        raise ValueError("coverage mismatch")
    return dict(results=rows, groups={k:sum(r[k]["met"] for r in rows) for k in ARMS})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mdf", type=Path)
    p.add_argument("nlms", type=Path)
    args = p.parse_args()
    print(json.dumps(evaluate(args.mdf, args.nlms), allow_nan=False))
