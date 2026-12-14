"""FE-F10-162. Frozen public evaluation; emit only aggregate window metrics."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_gap_public import recordings
from f10_jump_power import pinned, verify
from f10_jump_trace import controls
from f10_voice_ceiling import compare, evidence, measure, packed, run, signals


def replay(programs, key, x):
    backend, profile, jump = key
    echo, ref, _ = signals("jump" if jump else "echo")
    data = packed(echo+x, ref)
    fallback, parent, root = programs
    exe = Path(backend.lower())/"f10_stream"
    a, b = [run(folder/exe, profile, data) for folder in (parent, root)]
    restored = verify(a, b, ref, lambda: run(fallback/exe, profile, data))
    return (b["audio"][:, 0].astype(float), a["audio"][:, 3].astype(float),
            b["audio"][:, 3].astype(float), len(restored))


def score(programs, echoes, data, r, jump):
    key = r["backend"], r["profile"], jump
    near = np.rint(r["peak"]*data[r["corpus"], r["clip"]])
    x = np.pad(near, (32000, 0))
    normal, prior, out, restored = replay(programs, key, x)
    e, f = echoes[key]
    results = [measure(y, x, 0, 1) for y in (normal, prior, out, prior-e, out-f)]
    values = []
    for w in ("onset", "late"):
        a, b, c, d, g = (s[w] for s in results)
        if "relative_error" not in a:
            values.extend([None]*4)
        else:
            values.extend([c["relative_error"]-a["relative_error"],
                           c["projection"]-a["projection"],
                           c["relative_error"]-b["relative_error"],
                           g["relative_error"]-d["relative_error"]])
    valid = None not in values
    local = valid and max(values[2:4]+values[6:8]) <= 0
    original = valid and max(values[0], values[4]) <= 0 and (r["peak"] != 750 or values[5] >= .03)
    return dict(jump=jump, restored=restored, values=values, local=bool(local),
                original=bool(original), met=bool(local and original))


def evaluate(fallback, parent, root, ami, p808, arrays, dry_run):
    controls(parent, False)
    pinned(fallback, False, evidence("153.results", "a73d1af64f3a1662cbedb4517dbe230bc6b1f79dee1c0a011fbc817b8af026dd"))
    pinned(root, False, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    base = evidence("158.results", "36c23653da7ca3c4302ac90e3a8ad21f96841a0e4510b7d6ed0e34536389c746")
    old = evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    data = recordings(ami, p808, arrays)
    records = old["evaluation"]["rows"]
    if len(records) != 176:
        raise ValueError("public coverage")
    if dry_run:
        return dict(inputs=len(data), views=2*len(records))
    programs = fallback, parent, root
    echoes, controls_out = {}, []
    for r in base["development"]["rows"]:
        if r["scene"] not in ("echo", "jump"):
            continue
        jump = r["scene"] == "jump"
        key = r["backend"], r["profile"], jump
        x = np.zeros(64000)
        normal, prior, out, restored = replay(programs, key, x)
        a, b, c = [measure(y, x, 0, 1) for y in (normal, prior, out)]
        if c != r["out"] or not compare("echo", a, c):
            raise ValueError("echo control drift")
        if jump:
            raw = packed(*signals("jump")[:2])
            y = run(fallback/key[0].lower()/"f10_stream", key[1], raw)
            limit = measure(y["audio"][:, 3], x, 0, 1)["onset"]["power"]
            if not (c["onset"]["power"] < b["onset"]["power"] and c["onset"]["power"] <= limit):
                raise ValueError("echo regression")
        echoes[key] = prior, out
        controls_out.append(dict(key=key, restored=restored, score=c))
    if len(echoes) != 8:
        raise ValueError("echo coverage")
    jobs = [(r, jump) for r in records for jump in (False, True)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda job: score(programs, echoes, data, *job), jobs))
    return dict(met=all(r["met"] for r in rows), order="53.evaluation.rows, each steady then jump",
                windows=["onset", "late"], columns=["error_vs_normal", "projection_vs_normal",
                "error_vs_154", "paired_error_vs_154"], controls=controls_out, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("fallback", "parent", "root", "ami", "p808", "arrays"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
