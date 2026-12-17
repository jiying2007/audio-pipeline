"""FE-F10-153. Measure direction replacement independently of peak clipping."""
import argparse
from pathlib import Path
import json

import numpy as np

from f10_voice_ceiling import assess, compare, evidence, measure, packed, run, signals, wave


def evaluate(parent, root, san, dry_run):
    src = evidence("152.results", "5e962e6613dd30782a8717fde6dae70537cede43ba3f122b1843ecc9033bb0bb")
    assess(parent, san, True)
    old = evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    extra = [dict(r, hz=None) for r in old["development"]["rows"]
             if r["scene"] not in ("weak", "echo")]
    if len(extra) != 16:
        raise ValueError("controls")
    if dry_run:
        return dict(views=40)
    rows = []
    for r in src["development"]["rows"] + extra:
        hz, profile, backend = r["hz"], r["profile"], r["backend"]
        scene = r.get("scene", "weak" if hz else "echo")
        mic, ref, x = wave(hz) if hz else signals(scene)
        data = packed(mic, ref)
        path = Path(backend.lower()+("san" if san else ""))/"f10_stream"
        base = run(parent/path, profile, data)
        new = run(root/path, profile, data)
        if (base["audio"][:, :3].tobytes() != new["audio"][:, :3].tobytes()
                or base["shadow"].tobytes() != new["shadow"].tobytes()):
            raise ValueError("upstream drift")
        a = base["audio"].astype(float)
        limited = (a[:, 1]**2).sum(1) > (a[:, 0]**2).sum(1)*10**.03
        active = new["active"].astype(bool)
        same = limited | ~active
        if (active[0] or base["audio"][same, 3].tobytes() != new["audio"][same, 3].tobytes()
                or not np.array_equal(base["active"][limited], active[limited])):
            raise ValueError("bypass drift")
        if hz == 3376:
            changed = packed(np.where(np.arange(len(mic)) < 40000, mic, 0), ref)
            if run(root/path, profile, changed)[:250].tobytes() != new[:250].tobytes():
                raise ValueError("future input")
        normal, before, out = [measure(y, x, 0, 1) for y in
                               (a[:, 0], a[:, 3], new["audio"][:, 3])]
        if normal != r["normal"] or before != (r["candidate"] if hz is None else r["out"]):
            raise ValueError("historical drift")
        added = active & ~limited
        rows.append(dict(backend=backend, profile=profile, scene=scene, hz=hz,
                         prior=before, normal=normal, out=out, added=int(added.sum()),
                         late_added=int(added[301:].sum()), prior_met=compare(scene, normal, before),
                         met=compare(scene, normal, out)))
    return dict(met=len(rows) == 40 and all(r["met"] for r in rows), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
