"""FE-F10-122. Paired sub-frame shifts of the second speech burst."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests/research/f10_reference"))
from onset_sweep import RATE, cases, digest, evidence, fixtures, measure, render, variants


def flags(s):
    return [s["delta"] >= -.3, *(v >= 3 for v in s["gap"] + s["end"])]


def assess(programs):
    frozen = evidence("120.results", "c746cafd6b31e1095105096917cbf90b43d7c126c17fbbc4e89d9905c8bded61")
    origin = {r["mode"]: r for r in frozen["timing"]["rows"]
              if (r["case"], r["lead"], r["kind"], r["scale"], r["hop"]) == (5, 1, "mid", .5, 157)}
    data = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")
    cal, = [c for c in data["development"]["calibration"] if c["case"] == 5]
    raw, = [raw for c, _, raw, _ in cases((5, 13)) if c["case"] == 5]
    if digest(raw[3*RATE:4*RATE, 0].astype("<i2")) != cal["sha256"]:
        raise ValueError("calibration drift")
    windows = {t: w for k, t, *w in fixtures() if k == 5}
    quiet = windows[4][2]
    noise = raw[4*RATE:4*RATE+330*160].astype(float)
    lead = noise.copy()
    lead[:RATE] += windows[4][4][:, None]
    voice = .5 * windows[5][4]
    arms = (programs[:2], programs[2:])
    refs = [render(exes, quiet, cal, lead)[0] for exes in arms]
    rows = []
    for mode, other in variants(voice):
        for offset in range(-320, 321, 40):
            start = 157*160 + offset
            pair = lead.copy()
            pair[start:start+RATE] += np.column_stack((voice, other))
            scores = []
            for j, exes in enumerate(arms):
                frames, key = render(exes, quiet, cal, pair)
                stop = start//160 - 1
                if frames[:stop].tobytes() != refs[j][:stop].tobytes():
                    raise ValueError("prefix drift")
                scores.append(measure(frames, pair, noise, start, voice))
            if offset == 0 and (key != origin[mode]["sha256"] or scores != origin[mode]["scores"]):
                raise ValueError("anchor drift")
            rows.append(dict(mode=mode, offset=offset, sha256=key, scores=scores))
    if len(rows) != 136 or len({r["sha256"] for r in rows}) != 136 or len(origin) != 8:
        raise ValueError("coverage")
    a, b = np.array([[flags(s) for s in r["scores"]] for r in rows]).transpose(1, 0, 2)
    return dict(met=not (a & ~b).any(), counts=[x.sum(0).tolist() for x in (a, b, ~a & b, a & ~b)],
                rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", nargs=4, type=Path, help="90, 90san, 120, 120san")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in args.programs]
    if hashes != ["8a0e8e78da687744086191dfe951aa783b5609f32380c73d4d58e96acd02dbfd",
                  "8347b2459dacff119253db08245344c25c07675b4fafead274d8dd829f981bb2",
                  "3d3085749ffbe2eefb95490a6946327f6c10e2bf699eda2f645841ff81380712",
                  "d498e7ee06548fe9c841ade4c4e80d2f43f33805f751042985855b404551dfa8"]:
        parser.error("unexpected probe identity or order")
    print(json.dumps(dict(hashes=hashes) if args.dry_run else assess(args.programs), allow_nan=False))
