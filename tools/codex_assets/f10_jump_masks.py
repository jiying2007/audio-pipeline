"""FE-F10-191. Paired per-frame activation and projection attribution."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_jump_components import compare, evidence, measure, packed, pinned, run, signals, wave


def evaluate(root, san, dry_run):
    pinned(root, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    def cases(n, sha):
        rows = evidence(n+".results", sha)["development"]["rows"]
        return {(r["backend"], r["profile"]): r for r in rows
                if r["hz"] == 3376 and r.get("scene", "jump") == "jump"}
    pos = cases("189", "db0e28d8a122bb7cad4cdac236eca9fd494befdd3634b5601ac390b07a27ad05")
    pair = cases("190", "ff3efb6ccfbbbd3348d7d3ff20c7c9295c81d260581524399f815d43737343eb")
    if len(pos) != 4 or pos.keys() != pair.keys():
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(pos))
    rows = []
    mic, ref, _ = signals("jump")
    x = wave(3376)[2]
    for key, r in pair.items():
        backend, profile = key
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        masks, gains = [], []
        for target, locked, passed in ((x, pos[key]["scores"], r["positive"]),
                                       (-x, r["negative_scores"], r["negative"])):
            y = run(exe, profile, packed(mic+target, ref))
            a, b = [y["audio"][:, i].astype(float) for i in (0, 3)]
            scores = [measure(v, target, 0, 1) for v in (a, b)]
            if scores != locked or compare("weak", *scores) != passed:
                raise ValueError("historical score drift")
            t = target[48000:63840].reshape(99, 160)/32768
            g = np.sum((b[301:]-a[301:])*t, axis=1)/np.sum(t*t)
            if abs(g.sum()-(scores[1]["late"]["projection"]-scores[0]["late"]["projection"])) > 1e-10:
                raise ValueError("gain drift")
            gains.append(g)
            masks.append(y["active"][301:].astype(int))
        state = masks[0]*2+masks[1]
        if (301+np.flatnonzero(masks[0])).tolist() != pos[key]["active"]:
            raise ValueError("positive mask drift")
        diff = gains[1]-gains[0]
        counts = np.bincount(state, minlength=4)
        parts = np.bincount(state, weights=diff, minlength=4)
        if counts.sum() != 99 or abs(parts.sum()-diff.sum()) > 1e-10:
            raise ValueError("partition")
        rows.append(dict(backend=backend, profile=profile, counts=counts.tolist(),
                         difference=diff.sum(), contributions=parts.tolist(),
                         majority=bool(diff.sum()>0 and 2*parts[1]>diff.sum()),
                         frames=np.column_stack([state, *gains]).tolist()))
    return dict(met=sum(v["majority"] and v["backend"]=="MDF" for v in rows)==2, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
