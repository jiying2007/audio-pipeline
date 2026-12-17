"""FE-F10-54: exact signed accounting for output-boundary energy."""
import argparse
import json
from pathlib import Path

import numpy as np

from sparse_path import protocol, sparse


def split(parent, out, residual, mask):
    p, y = (x[201:].astype(float) for x in (parent, out))
    v = residual[200:399]
    enabled = mask[201:]
    old = p[1:, 0]-p[:-1, -1]
    new = y[1:, 0]-y[:-1, -1]
    scale = old@old
    if scale <= 0:
        raise ValueError("undefined baseline")
    code = 2*enabled[:-1].astype(int)+enabled[1:]
    groups = {}
    for i, name in enumerate(("off", "enter", "exit", "stay")):
        ids = code == i
        groups[name] = dict(count=int(ids.sum()), old=old[ids]@old[ids]/scale,
                            new=new[ids]@new[ids]/scale)
    gain = np.zeros(len(v))
    gain[enabled] = (np.linalg.norm(p[enabled], axis=1)/np.linalg.norm(v[enabled], axis=1)
                     * (1-2*np.finfo(np.float32).eps))
    if not np.array_equal((v[enabled]*gain[enabled, None]).astype(np.float32), y[enabled]):
        raise ValueError("replacement reconstruction")
    ids = code == 3
    a, b = v[:-1, -1][ids], v[1:, 0][ids]
    left, right = gain[:-1][ids], gain[1:][ids]
    wave = (right+left)*(b-a)/2
    step = (right-left)*(b+a)/2
    total = new[ids]
    pieces = dict(wave=wave@total/scale, gain=step@total/scale,
                  rounding=(total-wave-step)@total/scale)
    inside = np.mean(np.diff(y, axis=1)**2)/np.mean(np.diff(p, axis=1)**2)
    delta = sum(g["new"]-g["old"] for g in groups.values())
    if (abs(sum(pieces.values())-groups["stay"]["new"]) > 1e-12 or
            abs((1+delta)/inside-protocol.seam(out)/protocol.seam(parent)) > 1e-12 or
            groups["off"]["new"] != groups["off"]["old"] or
            sum(g["count"] for g in groups.values()) != 198):
        raise ValueError("accounting mismatch")
    return dict(groups=groups, pieces=pieces, inside=inside, delta=delta)


def run(program, paths):
    source = protocol.evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    mic, ref, target = protocol.signals("weak")
    echo = mic-target
    cases = dict(original=mic, lag37=protocol.shift(echo, 37)+target,
                 lag240=protocol.shift(echo, 240)+target,
                 two=mic+np.rint(protocol.shift(echo, 37)/2), negative=target-echo)
    rows = []
    for r in source["development"]["rows"]+source["extra"]["rows"]:
        if r["scene"] != "weak":
            continue
        path = paths[("MDF", "NLMS").index(r["backend"])]
        m = cases[r["case"]]
        v = sparse(m, ref)
        base, parent, out, count = protocol.apply(program, path, r["profile"], m, ref, v)
        mask = np.any(out != parent, axis=1)
        if (count != mask.sum() or count != r["frames"] or
                protocol.seam(out) != r["seam"] or protocol.seam(parent) != r["parent_seam"] or
                any(protocol.measure(y, target, 0, 1) != r[k] for y, k in
                    ((base, "normal"), (parent, "parent"), (out, "candidate")))):
            raise ValueError("frozen output mismatch")
        rows.append(dict(case=r["case"], backend=r["backend"], profile=r["profile"],
                         **split(parent, out, v, mask)))
    if len(rows) != 20:
        raise ValueError("coverage")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", type=Path, nargs=2)
    args = parser.parse_args()
    print(json.dumps(run(args.program, args.paths), allow_nan=False))
