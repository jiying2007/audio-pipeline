"""Paired AEC replay one hop either side of the frozen development origin."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_gap_nominal import ARMS, IDS, LENGTHS, RATE, REFERENCE, cases, deviation, digest, groups, read, run


def inputs():
    raw = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if digest(raw) != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("source identity")
    pins = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
            for r in json.loads(raw)["stress"]["rows"]}
    jobs = []
    for case, _, mic, ref in cases(IDS):
        origin = int((case["window_sec"][0]-.5)*RATE)
        for ch in (0, 1):
            def crop(offset):
                start = origin+offset
                if start < 0 or start+64000 > min(len(mic), len(ref)):
                    raise ValueError("insufficient recording extent")
                w = slice(start, start+64000)
                return np.column_stack((mic[w, ch].reshape(-1, 160), ref[w].reshape(-1, 160))).astype("=i2")
            center = crop(0)
            for n in LENGTHS:
                if digest(center.tobytes()) != pins.pop((case["case"], ch, n)):
                    raise ValueError("center identity")
            for shift in (-1, 1):
                shifted = crop(shift*160)
                left, right = (center, shifted) if shift == 1 else (shifted, center)
                if left[1:].tobytes() != right[:-1].tobytes():
                    raise ValueError("overlap")
                jobs.extend((case["case"], ch, shift, n, shifted) for n in LENGTHS)
    if pins or len(jobs) != 160:
        raise ValueError("coverage")
    return jobs


def evaluate(base, candidate, pin, dry_run):
    read(407, pin)
    san = Path(str(candidate)+"san")
    if [digest(p.read_bytes()) for p in (base, candidate, san)] != ["bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e","51847b014a82b003b1f142a9502479cd26f93eb8dac2ce10a5a5555778e51a74","63871cd616ddacfb61736320a5313a842d69fcc2445a11e30ab5188c92f15569"]:
        raise ValueError("binary identity")
    jobs = inputs()
    if dry_run:
        return dict(views=len(jobs))

    def trial(job):
        case, ch, shift, n, data = job
        buf = data.tobytes()
        end = 200+n
        a, b = (run(exe, buf, n) for exe in (base, candidate))
        if case == IDS[0] and ch == 0:
            if run(san, buf, n).tobytes() != b.tobytes():
                raise ValueError("sanitizer")
            altered = data.copy()
            altered[200:end, 160:] = 123
            altered[end+1:] = 0
            if not np.array_equal(b[2:, :end+1], run(candidate, altered.tobytes(), n)[2:, :end+1]):
                raise ValueError("causality")
        allowed = a.copy()
        result = dict(case=case, channel=ch, shift=shift, frames=n, sha256=digest(buf))
        for label, arm in ARMS:
            windows = [(448, 462), (466, 484), (512, 518)] if arm == 2 else [(0, 48)]
            for lo, hi in windows:
                w = slice(end*160+lo, end*160+hi)
                allowed[arm].reshape(-1)[w] = b[arm].reshape(-1)[w]
            for tag, y in (("base_", a), ("", b)):
                result[tag+label] = {name: deviation(y[0], y[arm-1], y[arm], slice(end+lo, end+hi))
                                     for name, lo, hi in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50))}
        if allowed.tobytes() != b.tobytes():
            raise ValueError("write outside frozen segments")
        return result

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs))
    summary = []
    for shift in (-1, 1):
        block = [r for r in rows if r["shift"] == shift]
        for label, _ in ARMS:
            diff = [r[label]["total"]["delta_db"]-r["base_"+label]["total"]["delta_db"] for r in block]
            summary.append(dict(shift=shift, arm=label, groups=groups(block, label),
                                baseline=groups(block, "base_"+label), improved=int(sum(x < 0 for x in diff)),
                                regressed=int(sum(x > 0 for x in diff)), best=float(min(diff)), worst=float(max(diff))))
    return dict(rows=rows, summary=summary)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
