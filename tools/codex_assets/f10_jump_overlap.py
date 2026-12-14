"""FE-F10-159. Delay steps with simultaneous weak near-end onset."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_jump_power import pinned, verify
from f10_jump_trace import controls
from f10_voice_ceiling import compare, evidence, measure, packed, run, signals


def errors(new, old):
    return [new[w]["relative_error"]-old[w]["relative_error"] for w in ("onset", "late")]


def trial(fallback, parent, root, san, previous, delay):
    backend, profile = previous["backend"], previous["profile"]
    path = Path(backend.lower()+("san" if san else ""))/"f10_stream"
    echo, ref, zero = signals("echo")
    echo[32000:] = echo[32000-delay:-delay].copy()
    x = signals("weak")[2]
    row = dict(backend=backend, profile=profile, delay=delay)
    outputs = []
    for scene, target in (("echo", zero), ("weak", x)):
        data = packed(echo+target, ref)
        a, b, c = [run(folder/path, profile, data) for folder in (fallback, parent, root)]
        restored = verify(b, c, ref, lambda: a)
        y = [v["audio"][:, 3].astype(float) for v in (a, b, c)]
        outputs.append(y)
        normal = measure(c["audio"][:, 0], target, 0, 1)
        before, prior, out = [measure(v, target, 0, 1) for v in y]
        entry = dict(normal=normal, prior=prior, out=out, restored=restored,
                     original=compare(scene, normal, out))
        if scene == "echo":
            if delay == 1 and (out != previous["out"] or restored != previous["restored"]):
                raise ValueError("jump drift")
            i, j, k = [s["onset"]["power"] for s in (before, prior, out)]
            entry.update(vs154=10*np.log10(k/j), vs153=10*np.log10(k/i),
                         amplified=bool(j > i), safe=bool(k <= j and (j <= i or (k < j and k <= i))))
        else:
            entry["delta"] = errors(out, prior)
        row[scene] = entry
    pair = [measure(w-e, x, 0, 1) for e, w in zip(*outputs)]
    row["paired_delta"] = errors(pair[2], pair[1])
    row["local"] = bool(row["echo"]["safe"] and max(row["paired_delta"]+row["weak"]["delta"]) <= 0)
    row["met"] = row["local"] and row["echo"]["original"] and row["weak"]["original"]
    return row


def evaluate(fallback, parent, root, san, dry_run):
    controls(parent, san)
    pinned(fallback, san, evidence("153.results", "a73d1af64f3a1662cbedb4517dbe230bc6b1f79dee1c0a011fbc817b8af026dd"))
    source = evidence("158.results", "36c23653da7ca3c4302ac90e3a8ad21f96841a0e4510b7d6ed0e34536389c746")
    pinned(root, san, source)
    jobs = [(r, d) for r in source["development"]["rows"] if r["scene"] == "jump"
            for d in (1, 37, 159, 240, 319, 320)]
    if len(jobs) != 24:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=2*len(jobs))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(lambda job: trial(fallback, parent, root, san, *job), jobs))
    return dict(met=all(r["met"] for r in rows), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("fallback", "parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
