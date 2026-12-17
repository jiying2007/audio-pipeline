"""FE-F10-154. Isolate output magnitude with exact replacement masks."""
import argparse
from pathlib import Path
import json

import numpy as np

from f10_gap_paths import digest
from f10_voice_ceiling import compare, evidence, measure, packed, run, signals, wave


def evaluate(parent, root, san, dry_run):
    old = evidence("153.results", "a73d1af64f3a1662cbedb4517dbe230bc6b1f79dee1c0a011fbc817b8af026dd")
    hashes = {Path(p).parent.name: sha for sha, p in
              (s.split() for s in old["driver_hashes"].splitlines()) if p.endswith("f10_stream")}
    for backend in ("mdf", "nlms"):
        key = backend+("san" if san else "")
        if digest((parent/key/"f10_stream").read_bytes()) != hashes[key]:
            raise ValueError("control binary")
    if dry_run:
        return dict(views=len(old["development"]["rows"]))
    rows = []
    for r in old["development"]["rows"]:
        scene, hz = r["scene"], r["hz"]
        mic, ref, x = wave(hz) if hz else signals(scene)
        data = packed(mic, ref)
        path = Path(r["backend"].lower()+("san" if san else ""))/"f10_stream"
        a, b = [run(folder/path, r["profile"], data) for folder in (parent, root)]
        for field in ("shadow", "active"):
            if a[field].tobytes() != b[field].tobytes():
                raise ValueError("mask or history drift")
        if a["audio"][:, :3].tobytes() != b["audio"][:, :3].tobytes():
            raise ValueError("upstream drift")
        energies = (a["audio"].astype(float)**2).sum(2)
        cap = energies[:, 0]*10**.03
        changed = (energies[:, 1] <= cap) & (a["active"] == 1)
        if changed.sum() != r["added"] or changed[301:].sum() != r["late_added"]:
            raise ValueError("replacement count")
        if a["audio"][~changed, 3].tobytes() != b["audio"][~changed, 3].tobytes():
            raise ValueError("bypass drift")
        y = b["audio"][:, 3].astype(float)
        power = (y*y).sum(1)
        if np.any(power[changed] < cap[changed]*(1-1e-6)):
            raise ValueError("normalization")
        if measure(a["audio"][:, 3], x, 0, 1) != r["out"]:
            raise ValueError("control score")
        score = measure(y, x, 0, 1)
        ratios = power[changed]/energies[changed, 3]
        rows.append(dict(backend=r["backend"], profile=r["profile"], scene=scene, hz=hz,
                         normal=r["normal"], prior=r["out"], out=score, prior_met=r["met"],
                         peak_change_db=float(10*np.log10(max(ratios))) if ratios.size else None,
                         met=compare(scene, r["normal"], score)))
    return dict(met=len(rows) == 40 and all(r["met"] for r in rows), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
