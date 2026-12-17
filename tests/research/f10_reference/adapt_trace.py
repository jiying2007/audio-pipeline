"""FE-F10-29. Compare activity, AEC arguments, coefficient changes and metrics."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from meeting_transfer import clips
from period_transfer import REFERENCE, signals


def measure(folder, profile, near, old=None):
    mic, ref, _ = signals("echo")
    mic[32000:] += near
    pair = np.column_stack((mic.reshape(400, 160), ref.reshape(400, 160)))
    if not np.isfinite(pair).all() or abs(pair).max() > 32767:
        raise ValueError("bad input")
    data = pair.astype(np.int16).tobytes()
    observed = subprocess.run([folder/"f10_adapt", profile], input=data, capture_output=True,
                              timeout=45, check=True)
    expected = subprocess.check_output([folder/"f10_fixed", profile], input=data, timeout=45)
    if observed.stdout != expected:
        raise ValueError("observer changed output")
    frames = np.frombuffer(expected, np.float32).reshape(400, 483)
    trace = np.frombuffer(observed.stderr, np.float32).reshape(400, 12)
    if not np.isfinite(frames).all() or not np.isfinite(trace).all():
        raise ValueError("nonfinite trace")
    if not (np.array_equal(trace[:, 7:9], trace[:, 9:11]) and
            np.array_equal(trace[:, 7:9], frames[:, 1:3])):
        raise ValueError("activity to AEC mismatch")
    far, dt, change = trace[:, 9:].astype(bool).T
    if (change & (~far | dt)).any() or not change[:200].any():
        raise ValueError("coefficient gate mismatch")
    mic, ref, sm, sr, ratio, hold = trace[:, :6].T
    smooth = sm/(sr+np.float32(1e-12)) > ratio
    instant = mic/(ref+np.float32(1e-12))
    current = instant > np.float32(.90)*ratio
    remaining = 0
    for i in range(400):
        if far[i] and smooth[i] and current[i]:
            remaining = int(hold[i])
        elif not (far[i] and instant[i] > np.float32(.72)*ratio[i]):
            remaining = max(0, remaining-1)
        if remaining != trace[i, 6] or dt[i] != (far[i] and remaining > 0):
            raise ValueError("decision mismatch")
    if old is not None:
        x = near[:-160]/32768
        y = frames[201:, 323:].astype(float).ravel()
        power = np.sum(x*x)
        if (int(dt[200:].sum()) != old["dt_frames"] or
                abs(np.sum(x*y)/power-old["normal"]["projection"]) > 1e-10 or
                abs(np.sum((x-y)**2)/power-old["normal"]["relative_error"]) > 1e-10):
            raise ValueError("batch 19 result changed")
    elif not dt[200:].any():
        raise ValueError("positive control never triggered")
    counts = dict(no_far=~far, smooth_fail=far & ~smooth, instant_pass=far & current,
                  instant_fail=far & smooth & ~current, onset=far & smooth & current,
                  dt=dt, changed=change)
    return dict(input_sha256=hashlib.sha256(data).hexdigest(),
                max_smooth_fraction=float(np.max((sm/(sr+np.float32(1e-12))/ratio)[200:])),
                max_instant_fraction=float(np.max((instant/(np.float32(.9)*ratio))[200:])),
                **{k:int(v[200:].sum()) for k, v in counts.items()})


def run(ami, builds):
    old = json.loads(REFERENCE.with_name("FE_F10_19.results.json").read_text())["speech"]["ami"]
    controls = {(r["source"], r["peak"], r["backend"], r["profile"]):r for r in old}
    if len(controls) != 96 or len(old) != 96:
        raise ValueError("control coverage")
    sources = {i["meeting"]+"."+i["agent"]:x for i, x in clips(ami)}
    positive = np.rint(24000*np.sin(2*np.pi*431*np.arange(32000)/16000))
    rows, positives = [], []
    for backend, folder in zip(("MDF", "NLMS"), builds):
        flags = (folder/"CMakeCache.txt").read_text().splitlines()
        if "AP_AEC_BACKEND:STRING="+backend not in flags or "AP_NS_ESTIMATOR:STRING=EMA" not in flags:
            raise ValueError("build mismatch")
        for profile in ("call", "assistant"):
            base = dict(backend=backend, profile=profile)
            positives.append(dict(**base, **measure(folder, profile, positive)))
            for name, signal in sources.items():
                for peak in (750, 3000):
                    prior = controls.pop((name, peak, backend, profile))
                    result = measure(folder, profile, np.rint(signal*peak), prior)
                    rows.append(dict(**base, source=name, peak=peak, **result))
    if controls:
        raise ValueError("missing inputs")
    return dict(positive=positives, ami=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ami", type=Path)
    parser.add_argument("builds", nargs=2, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.ami, args.builds), allow_nan=False))
