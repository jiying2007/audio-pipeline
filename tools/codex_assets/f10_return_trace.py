"""FE-F10-302. First-return confidence, measured before any later erasure."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_history_snapshot import IDS, RATE, REFERENCE, cases, deviation
from f10_interval_bound import recovery
from f10_snapshot_gate_bound import ARMS, read


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def render(exe, data, n):
    p = subprocess.run([exe, str(n)], input=data.tobytes(), check=True,
                       capture_output=True, timeout=45)
    y = np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160)
    v = np.frombuffer(p.stderr, "=f4").reshape(2)
    if not np.isfinite(y).all() or not np.all((0 <= v) & (v <= 1)):
        raise ValueError("invalid trace")
    return y.astype(float), v


def verify(exe, san, data, n, y, v):
    a, b = render(san, data, n)
    if a.tobytes() != y.tobytes() or b.tobytes() != v.tobytes():
        raise ValueError("sanitizer")
    for j, (arm, first, end) in enumerate(((2, 200, 200+n), (4, 198, 199))):
        changed = data.copy()
        changed[first:end, 160:] = 123
        changed[end+1:] = 0
        z, w = render(exe, changed, n)
        if v[j] != w[j] or not np.array_equal(y[arm, :end+1], z[arm, :end+1]):
            raise ValueError("hidden or future dependency")


def main(probe, dry_run):
    san = Path(str(probe)+"san")
    if [digest(p.read_bytes()) for p in (probe, san)] != [
            "9cc0256ae7396b2125f85aff3eb8cb5fe033c2259280cc1c23fdf0d8e3241137",
            "33e465ad36ddaea51465f513119b4bdeadd3b3c000e32ca924bae6c8a78e0f07"]:
        raise ValueError("binary drift")
    raw = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if digest(raw) != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("input drift")
    pins = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
            for r in json.loads(raw)["stress"]["rows"]}
    anchor = recovery(read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"))
    rows, seen, values = [], set(), {}
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            data = np.column_stack((mic[region, ch].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype("=i2")
            for n in (1, 2, 3):
                key = (case["case"], ch, n)
                if key in seen or digest(data.tobytes()) != pins[key]:
                    raise ValueError("input identity")
                seen.add(key)
                if dry_run:
                    continue
                y, v = render(probe, data, n)
                if key[:2] == (IDS[0], 0):
                    verify(probe, san, data, n, y, v)
                for label, i, q in zip(ARMS, (2, 4), v.tolist()):
                    for name, lo, hi in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                        score = deviation(y[0], y[i-1], y[i], slice(200+n+lo, 200+n+hi))
                        if score != anchor[key][label][name]:
                            raise ValueError("recovery drift")
                    context = (label, key[0], n if i == 2 else None)
                    if values.setdefault(context, q) != q:
                        raise ValueError("channel or duration drift")
                rows.append(dict(key=key, **dict(zip(ARMS, v.tolist()))))
    if seen != set(anchor):
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(seen))
    distinct = {a: len({r[a] for r in rows}) for a in ARMS}
    return dict(rows=rows, distinct=distinct, met=min(distinct.values()) >= 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(parser.parse_args())), allow_nan=False))
