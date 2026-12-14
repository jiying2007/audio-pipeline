"""FE-F10-330. Observe frozen NLMS return decisions without changing samples."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_render_gain_stress import IDS, RATE, REFERENCE, cases, deviation, digest


def trace(programs, buf, n):
    base, normal, san = [subprocess.run([p, str(n)], input=buf, timeout=15,
                                        capture_output=True, check=True) for p in programs]
    if (base.stderr or base.stdout != normal.stdout or normal.stdout != san.stdout
            or normal.stderr != san.stderr):
        raise ValueError("trace changed output")
    audio = np.frombuffer(base.stdout, dtype=np.float32).reshape(5, 400, 160).astype(float)
    if not np.all(np.isfinite(audio)):
        raise ValueError("audio")
    events = []
    for line in normal.stderr.decode("ascii").splitlines():
        arm, frame, value, repeated, applied = line.split()
        x = float.fromhex(value)
        low, high = (4/16, 5/16) if int(repeated) else (151/256, 152/256)
        if not np.isfinite(x) or int(applied) != int(low <= x <= high):
            raise ValueError("boundary")
        events.append([int(arm), int(frame), int(repeated), x, int(applied)])
    if [e[:3] for e in events] != [[2, 200+n, 0], [4, 199, 0], [4, 200+n, 1]]:
        raise ValueError("event order")
    return audio, events


def evaluate(base, probe, dry_run):
    programs = [base, probe, Path(str(probe)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "f8abfc3bf2f36ebadb527022c8303c7c3400596b72a8a4e46683344303a63204",
            "9a66a96f6ff0657b52e68f386b0568a9a9dcc106c8d677bb68bf9b1a6bfc7fec",
            "e5ba29172ee3f234ce4594c7c0a69a5c63439bc7eb5e4ef54d7232b2506add88"]:
        raise ValueError("program drift")
    raw = REFERENCE.with_name("FE_F10_318.results.json").read_bytes()
    if digest(raw) != "bddff9bb49a4a205ef5ddc05b176f916894b0c5efef3b8904da8c02a99f8a568":
        raise ValueError("prior drift")
    old = {tuple(r["key"]): r for r in json.loads(raw)["development"]["rows"]}
    raw = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if digest(raw) != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("input drift")
    pins = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
            for r in json.loads(raw)["stress"]["rows"]}
    rows, lost, kept, flips = [], [], [], []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for channel in (0, 1):
            data = np.column_stack((mic[region, channel].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype("=i2")
            for n in (1, 2, 3):
                key = case["case"], channel, n
                end = 200+n
                changed = data.copy()
                changed[end, 160:] = np.rint(data[end, 160:].astype(float)*.99)
                if digest(data.tobytes()) != pins[key] or digest(changed.tobytes()) != old[key]["digest"]:
                    raise ValueError("identity")
                if dry_run:
                    continue
                a, before = trace(programs, data.tobytes(), n)
                b, after = trace(programs, changed.tobytes(), n)
                if before[1] != after[1] or not np.array_equal(a[:, :end], b[:, :end]):
                    raise ValueError("future leakage")
                rows.append(dict(key=key, before=before, after=after))
                for arm, idx, pos in (("single", 2, 0), ("double", 4, 2)):
                    prior = old[key][arm]
                    score = deviation(b[0], b[idx-1], b[idx], slice(end, end+50))["delta_db"]
                    if score != prior["candidate"]:
                        raise ValueError("score drift")
                    pair = before[pos][-1], after[pos][-1]
                    item = [*key, arm, *pair]
                    if pair[0] != pair[1]:
                        flips.append(item)
                    if prior["original_delta"] < 0:
                        (kept if score < prior["base"] else lost).append(item)
    if dry_run:
        return dict(views=len(old))
    if len(rows) != 48 or {r["key"] for r in rows} != set(old):
        raise ValueError("coverage")
    met = (len(lost) == 2 and len(kept) == 4 and all(r[-2:] == [1, 0] for r in lost)
           and all(r[-2:] == [1, 1] for r in kept))
    return dict(met=met, lost=lost, kept=kept, flips=flips, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
