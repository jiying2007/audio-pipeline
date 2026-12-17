"""FE-F10-157. Validate causal rejection against a separate lag search."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_jump_trace import THRESHOLD, controls, match
from f10_voice_ceiling import compare, measure, packed, run, signals, wave


def check_guard(a, b, ref):
    if (a["audio"][:, :3].tobytes() != b["audio"][:, :3].tobytes() or
            a["shadow"].tobytes() != b["shadow"].tobytes()):
        raise ValueError("upstream drift")
    energy = (a["audio"].astype(float)**2).sum(2)
    added = (energy[:, 1] <= energy[:, 0]*10**.03) & (a["active"] == 1)
    reject = np.zeros(400, dtype=bool)
    for index in np.flatnonzero(added):
        i = int(index)
        reject[i] = match(a["shadow"][i-1], ref, i)[1] > THRESHOLD
    expected = a["audio"][:, 3].copy()
    expected[reject] = a["audio"][reject, 2]
    if (not np.array_equal(b["active"], a["active"]*(~reject)) or
            b["audio"][:, 3].tobytes() != expected.tobytes()):
        raise ValueError("rejection mismatch")
    return np.flatnonzero(reject).tolist()


def evaluate(parent, root, san, dry_run):
    old = controls(parent, san)
    if dry_run:
        return dict(views=len(old))
    rows = []
    for r in old:
        scene, hz = r["scene"], r["hz"]
        mic, ref, x = wave(hz) if hz else signals(scene)
        data = packed(mic, ref)
        path = Path(r["backend"].lower()+("san" if san else ""))/"f10_stream"
        a, b = [run(folder/path, r["profile"], data) for folder in (parent, root)]
        rejected = check_guard(a, b, ref)
        if scene == "jump":
            altered = packed(np.where(np.arange(len(mic)) < 33760, mic, 0),
                             np.where(np.arange(len(ref)) < 33760, ref, 0))
            if run(root/path, r["profile"], altered)[:211].tobytes() != b[:211].tobytes():
                raise ValueError("future input")
        if measure(a["audio"][:, 3], x, 0, 1) != r["out"]:
            raise ValueError("154 score drift")
        out = measure(b["audio"][:, 3], x, 0, 1)
        p = out["onset"]["power"]
        p154 = r["out"]["onset"]["power"]
        p153 = r["prior"]["onset"]["power"]
        local = p < p154 and p <= p153 if scene == "jump" else not rejected
        rows.append(dict(scene=scene, hz=hz, backend=r["backend"], profile=r["profile"],
                         rejected=rejected, out=out, vs154=10*np.log10(p/p154),
                         vs153=10*np.log10(p/p153), local=bool(local),
                         met=compare(scene, r["normal"], out)))
    return dict(met=len(rows) == 40 and all(r["met"] and r["local"] for r in rows),
                local=all(r["local"] for r in rows), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
