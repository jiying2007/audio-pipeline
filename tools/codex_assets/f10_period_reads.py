"""FE-F10-135. Trace the source samples of the winning recovery period."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_factorial import IDS, LENGTHS, RATE, cases, deviation, groups, key, locked


def reads(lag, lost):
    if not 80 <= lag <= 768-lost-80:
        raise ValueError("lag outside history")
    # One-based distance from the end of the history preceding the second gap.
    def counts(offsets):
        return [sum(a <= v <= b for v in offsets) for a, b in ((1, 160), (161, 320), (321, 768))]
    return dict(match=counts(range(lag+1, lag+81)),
                check=counts([lag-(lost+i) % lag for i in range(80)]),
                fill=counts([lag-i % lag for i in range(lost)]))


def check():
    if (reads(80, 160)["match"] != [80, 0, 0] or reads(160, 160)["fill"] != [160, 0, 0]
            or reads(161, 160)["fill"] != [159, 1, 0]
            or reads(320, 160)["match"] != [0, 0, 80]
            or reads(320, 160)["check"] != [80, 0, 0]):
        raise ValueError("distance boundary")
    for lag in (79, 529):
        try:
            reads(lag, 160)
        except ValueError:
            continue
        raise ValueError("invalid lag accepted")


def run(exe, data, n):
    p = subprocess.run([exe, str(n)], input=data, capture_output=True, check=True, timeout=45)
    y = np.frombuffer(p.stdout, np.float32).reshape(5, 400, 160).astype(float)
    if not np.isfinite(y).all():
        raise ValueError("nonfinite")
    periods = {}
    for line in p.stderr.splitlines():
        step, lost, lag = map(int, line.split())
        arm, frame = divmod(step-1, 400)
        if ((arm, frame) not in ((2, 200+n), (4, 199), (4, 200+n))
                or lost != (160 if frame == 199 else 160*n) or step in periods):
            raise ValueError("unexpected recovery")
        reads(lag, lost)
        periods[step] = lag
    return y, periods


def audit(probe, sanitized, dry):
    check()
    hashes = {key(r): r["input_sha256"] for r in locked("08",
              "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e")["stress"]["rows"]}
    old, limited = [{key(r): r["double"] for r in locked(n, sha)["development"]["rows"]}
                    for n, sha in ((128, "a2f03d647a6b1f2a01dcc29b7c67bf5e10ae908cb2b39aa4eb97a93f7f19b372"),
                                   (134, "ec7881062b298d127d824964190ed740e1b6e56755b4f7b82ca7dd436d670b2e"))]
    if dry:
        return dict(views=len(hashes))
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
                    raise ValueError("input drift")
                end = 200+n
                y, log = run(probe, data, n)
                if case["case"] == IDS[0] and ch == 0:
                    z, info = run(sanitized, data, n)
                    if not np.array_equal(y, z) or log != info:
                        raise ValueError("sanitizer drift")
                    changed = x.copy()
                    changed[198, 160:] = 123
                    changed[200:end, 160:] = -123
                    changed[end+1:] = 0
                    z, info = run(probe, changed.tobytes(), n)
                    if not np.array_equal(y[3:, :end+1], z[3:, :end+1]) or any(
                            info.get(i) != log.get(i) for i in (1800, 1601+end)):
                        raise ValueError("masked or future dependency")
                prior = old.pop(key(row))
                row["double"] = {}
                for k, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                    score = deviation(y[0], y[3], y[4], slice(end+a, end+b))
                    if score != prior[k]:
                        raise ValueError("control drift")
                    row["double"][k] = score
                first, second = log.get(1800), log.get(1601+end)
                change = limited.pop(key(row))["total"]["delta_db"] - prior["total"]["delta_db"]
                if not first and change:
                    raise ValueError("limit without estimate")
                rows.append(dict(row, first=first, second=second, change=change,
                                 distances=reads(second, n*160) if second else None))
    loss = [r for r in rows if r["change"] > 0]
    if hashes or old or limited or len(loss) != 32 or len(rows) != 80:
        raise ValueError("coverage")
    counts = {k: sum(bool(r["first"] and r["second"] and r["distances"][k][1]) for r in loss)
              for k in ("match", "check", "fill")}
    return dict(met=counts["fill"] > 16, counts=counts, groups=groups(rows, "double"), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("sanitized", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(audit(args.probe, args.sanitized, args.dry_run), allow_nan=False))
