"""FE-F10-38. Test only the frame power ceiling on frozen peak outputs."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from feasibility import ROOT, checked
from peak_analysis import candidate, compare, fixed, measure


def limit(program, normal, protected):
    packet = np.column_stack((normal, protected)).astype(np.float32)
    p = subprocess.run([program], input=packet.tobytes(), check=True, capture_output=True, timeout=20)
    out = np.frombuffer(p.stdout, np.float32).reshape(400, 160)
    maximum = (normal.astype(float)**2).sum(axis=1)*10**0.03
    active = (protected.astype(float)**2).sum(axis=1) > maximum
    if (p.stderr or not np.isfinite(out).all() or ((out.astype(float)**2).sum(axis=1) > maximum).any()
            or out[~active].tobytes() != protected[~active].tobytes()):
        raise ValueError("invalid ceiling or bypass")
    return out, int(active.sum())


def stress(program):
    zero = np.zeros((400, 160), np.float32)
    if limit(program, zero, np.ones_like(zero))[0].any() or limit(program, zero, zero)[1]:
        raise ValueError("unsafe silence")
    for code, raw in ((2, bytes(1279)), (3, np.full(320, np.inf, np.float32).tobytes()),
                      (3, np.full(320, np.nan, np.float32).tobytes())):
        p = subprocess.run([program], input=raw, capture_output=True, timeout=10)
        if p.returncode != code or p.stdout or p.stderr:
            raise ValueError("bad input accepted")


def run(program, paths):
    stress(program)
    a, b = [checked(n, (ROOT/f"FE_F10_{n}.results.json").read_bytes()) for n in ("33", "33N")]
    records = a["development"]["rows"]+[dict(backend=("MDF", "NLMS")[i//2], **r)
                                         for i, r in enumerate(b["rows"])]
    rows = []
    for r in records:
        backend, profile, scene = r["backend"], r["profile"], r["scene"]
        path = paths[("MDF", "NLMS").index(backend)]
        data, normal, target = fixed(path/"reference", profile, scene)
        raw, count = candidate(path, data)
        if (count != r["capped"] or measure(normal, target*32768, 0, 1) != r["normal"]
                or measure(raw, target*32768, 0, 1) != r["candidate"]):
            raise ValueError("parent drift")
        out, capped = limit(program, normal, raw[:, :160])
        modified = np.frombuffer(data, np.float32).reshape(400, 323).copy()
        modified[250:, 3:] = 0
        future, _ = candidate(path, modified.tobytes())
        control = normal.copy()
        control[250:] = 0
        if limit(program, control, future[:, :160])[0][:250].tobytes() != out[:250].tobytes():
            raise ValueError("noncausal output")
        result = measure(out, target*32768, 0, 1)
        rows.append(dict(backend=backend, profile=profile, scene=scene, limited_frames=capped,
                         normal=r["normal"], candidate=result, met=compare(scene, r["normal"], result)))
    return dict(rows=rows, met=len(rows) == 24 and all(r["met"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", nargs=2, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.program, args.paths), allow_nan=False))
