"""FE-F10-335. Observe period support without changing the return decision."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_cosine_interval_bound import IDS, RATE, cases, digest, index, read, recovery


def similarity(a, b):
    xy = a @ b
    return xy / np.sqrt((a @ a)*(b @ b)) if xy > 0 else 0.


def observe(programs, key, data, expected):
    n = key[-1]
    def run(p):
        return subprocess.run([p, str(n)], input=data.tobytes(), capture_output=True,
                              timeout=15, check=True)
    base, normal, san = map(run, programs)
    if (base.stderr or base.stdout != normal.stdout or normal.stdout != san.stdout
            or normal.stderr != san.stderr or len(base.stdout) != 5*400*160*4):
        raise ValueError("audio or trace drift")
    lines = normal.stderr.decode("ascii").splitlines()
    if len(lines) != 3:
        raise ValueError("coverage")
    out = []
    for j, line in enumerate(lines):
        arm, frame, value, repeated, applied, period, support = line.split()
        event = [int(arm), int(frame), int(repeated), float.fromhex(value), int(applied)]
        if event != expected[j]:
            raise ValueError(("frozen event", key, j, event, expected[j]))
        if j == 2:
            continue  # repeated return uses 314; no synthetic history in the first two
        period, score = int(period), float.fromhex(support)
        start = (200, 198)[j]
        if not period:
            if score:
                raise ValueError("unavailable period")
        else:
            if not 80 <= period <= 160:
                raise ValueError("invalid lag")
            history = data[:start, 160:].astype(float).ravel()
            current = data[int(frame), 160:].astype(float)
            confidence = similarity(history[-80:], history[-80-period:-period])
            predicted = history[-period:][(np.arange(160)+160*(int(frame)-start)) % period]
            cosine = np.float32(similarity(predicted, current))
            if float(cosine) != event[3] or float(np.float32(confidence*float(cosine))) != score:
                raise ValueError(("support drift", key, j, period, event, score))
        out.append([period, score])
    return out


def classify(rows, prior):
    base = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    fixed = recovery(read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"))
    history = read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d")
    tests = [index(history[t]["rows"], set(rows)) for t in ("pre", "early", "weak")]
    gains = [tuple(k) for k in prior["arms"]["single"]["target"]]
    if len(set(gains)) != 4 or any(not rows[k]["before"][0][0] for k in gains):
        raise ValueError("target coverage")
    values = [rows[k]["before"][0][1] for k in gains]
    low, high = min(values), max(values)
    def active(k, tag, j):
        lag, x = rows[k][tag][j]
        return lag > 0 and low <= x <= high
    blocked = []
    for k in sorted(rows):
        if (fixed[k]["single"]["total"]["delta_db"] > base[k]["single"]["total"]["delta_db"]
                or any(r[k]["candidate"]["single"]["error"] > r[k]["baseline"]["single"]["error"]
                       or r[k]["rounding"]["single"]["beyond"] for r in tests)):
            blocked.append(k)
    result = {}
    for tag in ("before", "after"):
        result[tag] = dict(targets=[k for k in gains if active(k, tag, 0)],
                           conflicts=[k for k in blocked if active(k, tag, 0)],
                           previous=[k for k in sorted(rows) if active(k, tag, 1)])
    return dict(met=not result["before"]["conflicts"] and not result["before"]["previous"],
                low=low, high=high, diagnostics=result, rows=list(rows.values()))


def evaluate(original, probe, pin, dry_run):
    programs = [original, probe, Path(str(probe)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "41c71fe9d64b0f6383a2a05250419d2b1b85b918f1c8588dbc349c9403740a3a",
            "a1b0d110d09b81059d127e8fe87f7175273fb8982c75e5eac35a6a2354721177",
            "aaca756f815e06bffff112d6f4f4e2b81c59add87bc430e83f8de7d98e950316"]:
        raise ValueError("program drift")
    prior = read(333, pin)
    stress = read(332, "15fd54ad6819e9b44c958e52d678cf6543fc8c4b7a4b1f5fb40eea7537cfdbcc")
    keys = {tuple(r["key"]) for r in prior["rows"]}
    events = index(prior["rows"], keys)
    checks = index(stress["rows"], keys)
    if dry_run:
        return dict(views=len(keys))

    def analyze(job):
        key, data = job
        changed = data.copy()
        end = 200+key[-1]
        changed[end, 160:] = np.rint(data[end, 160:].astype(float)*.99)
        if digest(changed.tobytes()) != checks[key]["digest"]:
            raise ValueError("input drift")
        before = observe(programs, key, data, events[key]["before"])
        after = observe(programs, key, changed, events[key]["after"])
        if before[1] != after[1]:
            raise ValueError("future leakage")
        if key[:2] == (IDS[0], 0):
            cut = data.copy()
            cut[200:end, 160:] = 123
            cut[end+1:] = 0
            if observe(programs, key, cut, events[key]["before"]) != before:
                raise ValueError("hidden reference")
        return dict(key=key, before=before, after=after)

    jobs = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for channel in (0, 1):
            data = np.column_stack((mic[region, channel].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype("=i2")
            jobs.extend(((case["case"], channel, n), data) for n in (1, 2, 3))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = index(list(pool.map(analyze, jobs)), keys)
    for (i, ch, n), r in rows.items():
        if any(r[t] != rows[i, 1-ch, n][t] for t in ("before", "after")):
            raise ValueError("channel drift")
    return classify(rows, prior)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
