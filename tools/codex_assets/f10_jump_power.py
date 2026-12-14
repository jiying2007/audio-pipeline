"""FE-F10-158. Check amplitude rollback without suppressing direction changes."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_gap_paths import digest
from f10_jump_trace import THRESHOLD, controls, match
from f10_voice_ceiling import compare, evidence, measure, packed, run, signals, wave


def verify(old, new, ref, fallback):
    for field in ("shadow", "active"):
        if old[field].tobytes() != new[field].tobytes():
            raise ValueError("state or replacement mask")
    if old["audio"][:, :3].tobytes() != new["audio"][:, :3].tobytes():
        raise ValueError("upstream")
    power = (old["audio"].astype(float)**2).sum(2)
    eligible = (power[:, 1] <= power[:, 0]*10**.03) & (old["active"] == 1)
    restore = np.zeros(400, dtype=bool)
    for index in np.flatnonzero(eligible):
        i = int(index)
        restore[i] = match(old["shadow"][i-1], ref, i)[1] > THRESHOLD
    expected = old["audio"][:, 3].copy()
    if restore.any():
        other = fallback()
        if not np.array_equal(old["active"], other["active"]):
            raise ValueError("fallback mask")
        expected[restore] = other["audio"][restore, 3]
    if expected.tobytes() != new["audio"][:, 3].tobytes():
        raise ValueError("amplitude oracle")
    return np.flatnonzero(restore).tolist()


def pinned(folder, san, record):
    hashes = {Path(p).parent.name: h for h, p in
              (line.split() for line in record["driver_hashes"].splitlines()) if p.endswith("/f10_stream")}
    for backend in ("mdf", "nlms"):
        key = backend+("san" if san else "")
        if digest((folder/key/"f10_stream").read_bytes()) != hashes[key]:
            raise ValueError("incorrect binary")


def evaluate(fallback, parent, root, san, dry_run):
    old = controls(parent, san)
    pinned(fallback, san, evidence("153.results", "a73d1af64f3a1662cbedb4517dbe230bc6b1f79dee1c0a011fbc817b8af026dd"))
    if dry_run:
        return dict(views=len(old))
    rows = []
    for r in old:
        scene, hz = r["scene"], r["hz"]
        mic, ref, x = wave(hz) if hz else signals(scene)
        data = packed(mic, ref)
        path = Path(r["backend"].lower()+("san" if san else ""))/"f10_stream"
        profile = r["profile"]
        a, b = [run(folder/path, profile, data) for folder in (parent, root)]
        indices = verify(a, b, ref, lambda: run(fallback/path, profile, data))
        if scene == "jump":
            mm, rr = mic.copy(), ref.copy()
            mm[33760:] = rr[33760:] = 0
            if run(root/path, profile, packed(mm, rr))[:211].tobytes() != b[:211].tobytes():
                raise ValueError("future input")
        if measure(a["audio"][:, 3], x, 0, 1) != r["out"]:
            raise ValueError("154 score")
        out = measure(b["audio"][:, 3], x, 0, 1)
        p = out["onset"]["power"]
        p154, p153 = r["out"]["onset"]["power"], r["prior"]["onset"]["power"]
        local = p < p154 and p <= p153 if scene == "jump" else not indices
        rows.append(dict(scene=scene, hz=hz, backend=r["backend"], profile=profile,
                         restored=indices, out=out, vs154=10*np.log10(p/p154),
                         vs153=10*np.log10(p/p153), local=bool(local),
                         met=compare(scene, r["normal"], out)))
    return dict(met=len(rows) == 40 and all(r["met"] and r["local"] for r in rows),
                local=len(rows) == 40 and all(r["local"] for r in rows), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("fallback", "parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
