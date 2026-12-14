"""FE-F10-180. Audit selected periods on the unused recovery half-frame."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_factorial import IDS, LENGTHS, RATE, cases, deviation, groups, key, locked
from repeat_gap import run


def traced(exe, data, n):
    p = subprocess.run([exe, str(n)], input=data, timeout=45, capture_output=True, check=True)
    output = np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160)
    events = {}
    for line in p.stderr.decode().splitlines():
        step, lag, gain = line.split()
        arm, frame = divmod(int(step), 400)
        if (arm, frame) not in ((2, 200+n), (4, 199), (4, 200+n)) or int(step) in events:
            raise ValueError("unexpected event")
        events[int(step)] = int(lag), float.fromhex(gain)
    return output, events


def inspect_event(x, events, arm, n):
    end = 200+n
    event = events.get(arm*400+end)
    if event is None:
        return None
    lag, gain = event
    if not 80 <= lag <= 768-160*n-80 or not 0 < gain <= 1:
        raise ValueError("bounds")
    history = x[:200, 160:].astype(float).ravel()
    if arm == 4:
        if 1799 in events and lag > 160:
            raise ValueError("old estimate in period")
        history[198*160:199*160] = 0
    cycle = history[-lag:]
    phase = cycle[(160*n+np.arange(160)) % lag]
    current = x[end, 160:].astype(float)
    if phase[:80]@current[:80] <= 0:
        raise ValueError("nonpositive selected phase")
    # Offline labels only. The probe receives zeros throughout the erasure.
    truth = x[200:end, 160:].astype(float).ravel()
    estimate = (np.resize(cycle, len(truth)).astype("f4")*np.float32(gain)).astype(float)
    diff = estimate-truth
    return dict(lag=lag, gain=gain, positive=bool(phase[80:]@current[80:] > 0),
                mse_change=float((diff@diff-truth@truth)/len(truth)/32768**2))


def evaluate(parent, probe, sanitized, dry_run):
    base = locked(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea")
    if hashlib.sha256(parent.read_bytes()).hexdigest() != base["executable_sha256"]:
        raise ValueError("parent identity")
    hashes = {key(r): r["input_sha256"] for r in locked("08",
              "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e")["stress"]["rows"]}
    old = {key(r): r for r in base["development"]["rows"]}
    if dry_run:
        return dict(views=len(hashes))
    for exe in (probe, sanitized):
        run(exe, b"", 4, 1)
        run(exe, bytes(255999), 2, 2)
        run(exe, bytes(256001), 2, 2)
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            x = np.column_stack((mic[region, ch].reshape(400, 160),
                                 ref[region].reshape(400, 160))).astype(np.int16)
            data = x.tobytes()
            for n in LENGTHS:
                row = dict(case=case["case"], channel=ch, frames=n)
                if hashes.pop(key(row)) != hashlib.sha256(data).hexdigest():
                    raise ValueError("input")
                previous = old.pop(key(row))
                end = 200+n
                y, events = traced(probe, data, n)
                if run(parent, data, n).astype("=f4").tobytes() != y.tobytes():
                    raise ValueError("probe drift")
                if case["case"] == IDS[0] and ch == 0:
                    z, info = traced(sanitized, data, n)
                    if y.tobytes() != z.tobytes() or events != info:
                        raise ValueError("build drift")
                    changed = x.copy()
                    changed[200:end, 160:] = 123
                    changed[end+1:] = 0
                    z, info = traced(probe, changed.tobytes(), n)
                    if y[2:, :end+1].tobytes() != z[2:, :end+1].tobytes() or events != info:
                        raise ValueError("hidden reference")
                y = y.astype(float)
                for label, i in (("single", 1), ("double", 3)):
                    for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                        if deviation(*y[[0, i, i+1]], slice(end+a, end+b)) != previous[label][name]:
                            raise ValueError("score")
                    row[label] = dict(previous[label], event=inspect_event(x, events, i+1, n))
                rows.append(row)
    if old or hashes or len(rows) != 80:
        raise ValueError("coverage")
    summary = {}
    for label in ("single", "double"):
        summary[label] = {}
        if groups(rows, label) != base["development"]["groups"][label]:
            raise ValueError("groups")
        for positive in (False, True):
            sample = [r[label] for r in rows if r[label]["event"] and r[label]["event"]["positive"] == positive]
            summary[label][str(positive)] = dict(count=len(sample),
                improved=sum(v["change_db"] < 0 for v in sample),
                mse_improved=sum(v["event"]["mse_change"] < 0 for v in sample))
    return dict(summary=summary, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "probe", "sanitized"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
