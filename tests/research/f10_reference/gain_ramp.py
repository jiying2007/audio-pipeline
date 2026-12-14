"""FE-F10-55. Causal transition between consecutive protected gains."""
import json
import sys
from pathlib import Path

import numpy as np

from sparse_path import protocol, run, sparse

ORIGINAL = protocol.apply
RAMP = (1-np.cos(np.pi*np.arange(16)/15))/2


def transition(raw, v, mask):
    result = raw.copy()
    previous = None
    for i, active in enumerate(mask):
        if not active:
            previous = None
            continue
        norm = np.linalg.norm(raw[i].astype(float))
        gain = norm/np.linalg.norm(v[i-1])
        if previous is not None:
            frame = gain*v[i-1]
            frame[:16] = v[i-1, :16]*(previous+(gain-previous)*RAMP)
            scale = norm/np.linalg.norm(frame)*(1-2*np.finfo(np.float32).eps)
            result[i] = frame*scale
            gain *= scale
        previous = gain
    return result


def apply(program, path, profile, mic, ref, residual):
    normal, parent, raw, count = ORIGINAL(program, path, profile, mic, ref, residual)
    mask = (raw != parent).any(axis=1)
    if mask[0] or mask.sum() != count:
        raise ValueError("ambiguous replacement")
    y = transition(raw, residual, mask)
    changeable = mask & np.r_[False, mask[:-1]]
    if (not np.isfinite(y).all() or y[~changeable].tobytes() != raw[~changeable].tobytes()
            or np.any(np.sum(y.astype(float)**2, axis=1) >
                      np.sum(normal.astype(float)**2, axis=1)*10**.03)):
        raise ValueError("bypass or power")
    return normal, parent, y, count


def local(y):
    z = y[201:].astype(float)
    differences = np.diff(np.column_stack([z[:-1, -1], z[1:, :17]]), axis=1)
    if differences.shape != (198, 17):
        raise ValueError("invalid window")
    return dict(seam=protocol.seam(y), local=np.mean(differences**2),
                internal=np.mean(differences[:, 1:]**2), peak=np.max(abs(differences)))


def audit(program, paths):
    source = protocol.evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    mic, ref, x = protocol.signals("weak")
    echo = mic-x
    cases = dict(original=mic, lag37=protocol.shift(echo, 37)+x,
                 lag240=protocol.shift(echo, 240)+x,
                 two=mic+np.rint(protocol.shift(echo, 37)/2), negative=x-echo)
    rows = []
    for r in source["development"]["rows"]+source["extra"]["rows"]:
        if r["scene"] != "weak":
            continue
        path = paths[("MDF", "NLMS").index(r["backend"])]
        m = cases[r["case"]]
        v = sparse(m, ref)
        normal, parent, raw, count = ORIGINAL(program, path, r["profile"], m, ref, v)
        if (count != r["frames"] or protocol.seam(raw) != r["seam"] or
                any(protocol.measure(y, x, 0, 1) != r[k] for y, k in
                    ((normal, "normal"), (parent, "parent"), (raw, "candidate")))):
            raise ValueError("parent drift")
        out = transition(raw, v, (raw != parent).any(axis=1))
        a, b = local(raw), local(out)
        rows.append(dict(case=r["case"], backend=r["backend"], profile=r["profile"],
                         before=a, after=b, candidate=protocol.measure(out, x, 0, 1),
                         met=bool(b["seam"] < a["seam"] and b["local"] <= a["local"])))
    return dict(rows=rows, met=len(rows) == 20 and all(r["met"] for r in rows))


def check():
    mask = np.array([False, True, True, False, True, True])
    v = np.ones((len(mask), 160))
    raw = np.repeat(np.array([0, 2, 1, 0, 3, 2], dtype=np.float32)[:, None], 160, axis=1)
    y = transition(raw, v, mask)
    if (not np.array_equal(y[[0, 1, 3, 4]], raw[[0, 1, 3, 4]]) or
            not np.array_equal(y[3:], transition(raw[3:], v[3:], mask[3:])) or
            not y[2, 0] > y[2, -1]):
        raise ValueError("reset or bypass")


if __name__ == "__main__":
    check()
    if sys.argv[1:2] == ["--audit"]:
        print(json.dumps(audit(Path(sys.argv[2]), list(map(Path, sys.argv[3:]))), allow_nan=False))
    else:
        try:
            protocol.apply = apply
            run(sparse)
        finally:
            protocol.apply = ORIGINAL
