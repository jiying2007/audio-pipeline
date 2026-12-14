"""FE-F10-197. Enforce one S16 unit RMS only for additional replacements."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_jump_gates import compare, decode, evidence, measure, packed, pinned, run, signals, wave
from f10_jump_overlap import errors
from f10_rolling_guard import inputs, stimulus
from f10_selective_guard import lag2, check as check_lag


def eligible(v):
    energy = np.cumsum(v*v, axis=1)[:, -1]
    return (energy > v.shape[1]) & lag2(v)


def check():
    check_lag()
    carrier = np.tile([1., 1., -1., -1.], 40)
    cases = np.array([carrier*.99, carrier, carrier*1.01, np.ones(160)*2])
    if eligible(cases).tolist() != [False, False, True, False]:
        raise ValueError("quantum boundary")


def trial(parent, root, san, r):
    path = Path(r["backend"].lower()+("san" if san else ""))/"f10_stream"
    sign = r.get("sign", 0)
    if sign:
        echo, ref, _ = signals("jump")
        x = sign*wave(r["hz"])[2]
        mic = echo+x
    else:
        mic, ref, x = stimulus(r)
    data = packed(mic, ref)
    a, b = [run(folder/path, r["profile"], data) for folder in (parent, root)]
    bits, expected = decode(a, mic, ref)
    keep = np.r_[False, eligible(a["shadow"][:-1])]
    added = (bits == 8) & keep
    expected[~added] = a["audio"][~added, 3]
    if (a["audio"][:, :3].tobytes() != b["audio"][:, :3].tobytes()
            or a["shadow"].tobytes() != b["shadow"].tobytes()
            or expected.tobytes() != b["audio"][:, 3].tobytes()
            or not np.array_equal((bits == 0) | added, b["active"])):
        raise ValueError("causal implementation drift")
    if sign == 1 and r["hz"] == 3376:
        i = 350
        cut = data[:640*i]+bytes(640*(400-i))
        if run(root/path, r["profile"], cut)[:i].tobytes() != b[:i].tobytes():
            raise ValueError("future dependence")
    normal, old, new = [measure(v, x, 0, 1) for v in
                        (a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3])]
    if not sign and old != r["out"]:
        raise ValueError("historical drift")
    scene = r["scene"]
    row = dict(backend=r["backend"], profile=r["profile"], hz=r.get("hz"), sign=sign,
               delay=r.get("delay"), scene=scene, before=compare(scene, normal, old),
               after=compare(scene, normal, new), score=new, added=int(np.sum(added)), late_added=int(np.sum(added[301:])))
    return row, np.stack([a["audio"][:, 3], b["audio"][:, 3]]).astype(float)


def evaluate(parent, root, san, dry_run):
    check()
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    _, jobs = inputs()
    extra = evidence("159.results", "102e95db88ba6efd28e56261f8eeb68cc1c248a19fafeb665fd2618116d297c8")["development"]["rows"]
    for r in evidence("190.results", "ff3efb6ccfbbbd3348d7d3ff20c7c9295c81d260581524399f815d43737343eb")["development"]["rows"]:
        jobs.extend(dict(backend=r["backend"], profile=r["profile"], hz=r["hz"],
                         sign=s, scene="weak") for s in (1, -1))
    if len(jobs) != 128 or len(extra) != 24:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda r: trial(parent, root, san, r), jobs))
    rows = [v[0] for v in results]
    pairs = []
    for j, source in enumerate(extra):
        (echo, e), (weak, y) = results[40+2*j:42+2*j]
        if any(v[k] != source[k] for v in (echo, weak) for k in ("backend", "profile", "delay")):
            raise ValueError("pair drift")
        x = signals("weak")[2]
        old, new = [measure(v, x, 0, 1) for v in y-e]
        paired = [a+b for a, b in zip(errors(new, old), source["paired_delta"])]
        mixed = errors(weak["score"], source["weak"]["prior"])
        power = echo["score"]["onset"]["power"]-source["echo"]["out"]["onset"]["power"]
        pairs.append(dict(index=j, paired=paired, mixed=mixed, power=power,
                          met=bool(max(paired+mixed+[power]) <= 0)))
    regressions = [i for i, r in enumerate(rows) if r["before"] and not r["after"]]
    restored = sum(r["sign"] == 1 and r["backend"] == "MDF" and r["hz"] == 3376
                   and r["after"] and not r["before"] for r in rows)
    return dict(met=not regressions and restored == 2 and all(p["met"] for p in pairs),
                regressions=regressions, restored=restored, pairs=pairs, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
