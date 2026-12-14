"""FE-F10-201. Fixed three-part increment in a 32-part causal blend."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_quantum_guard import check, compare, decode, eligible, errors, evidence
from f10_quantum_guard import inputs, measure, packed, pinned, run, signals, stimulus, wave
from f10_quantum_extension import CASES


def trial(parent, root, san, r):
    path = Path(r["backend"].lower()+("san" if san else ""))/"f10_stream"
    sign = r.get("sign", 0)
    if "case" in r:
        hz, delay, gain = r["params"]
        _, ref, zero = signals("jump")
        mic = np.rint(gain*ref)
        mic[32000:] = mic[32000-delay:-delay].copy()
        x = sign*wave(hz)[2] if sign else zero
        mic += x
    elif sign:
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
    original = a["audio"][added, 3].astype(float)
    expected[added] = original+(expected[added].astype(float)-original)*(3/32)
    if (a["audio"][:, :3].tobytes() != b["audio"][:, :3].tobytes()
            or a["shadow"].tobytes() != b["shadow"].tobytes()
            or expected.tobytes() != b["audio"][:, 3].tobytes()
            or not np.array_equal((bits == 0) | added, b["active"])):
        raise ValueError("causal implementation drift")
    if "case" not in r and sign == 1 and r["hz"] == 3376:
        i = 350
        cut = data[:640*i]+bytes(640*(400-i))
        if run(root/path, r["profile"], cut)[:i].tobytes() != b[:i].tobytes():
            raise ValueError("future dependence")
    normal, old, new = [measure(v, x, 0, 1) for v in
                        (a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3])]
    if "out" in r and old != r["out"]:
        raise ValueError("historical drift")
    scene = r["scene"]
    row = dict(backend=r["backend"], profile=r["profile"], hz=r.get("hz"), sign=sign,
               delay=r.get("delay"), scene=scene, before=compare(scene, normal, old),
               after=compare(scene, normal, new), score=new, baseline=old, added=int(np.sum(added)), late_added=int(np.sum(added[301:])))
    return row, np.stack([a["audio"][:, 3], b["audio"][:, 3]]).astype(float)


def extension(index, params, values):
    echo, control = values[0]
    power = [echo["score"][w]["power"]-echo["baseline"][w]["power"] for w in ("onset", "late")]
    rows = []
    for row, y in values[1:]:
        target = row["sign"]*wave(params[0])[2]
        old, new = [measure(v, target, 0, 1) for v in y-control]
        paired = errors(new, old)
        mixed = errors(row["score"], row["baseline"])
        if y[:, :200].tobytes() != control[:, :200].tobytes():
            raise ValueError("unpaired prefix")
        rows.append(dict(**row, mixed=mixed, paired=paired,
                         met=bool(row["after"] and (not index or max(paired+mixed) <= 0))))
    return dict(case=index, echo=echo, power=power, rows=rows,
                met=bool(echo["after"] and max(power) <= 0 and all(v["met"] for v in rows)))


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
    extensions = evidence("199.results", "5fb559cc85572735fb8d71806cf16cf6be2de47ec69a47ac043ab65a4d4fe0e9")["development"]["results"]
    for group in extensions:
        i = group["case"]
        for sign, baseline in zip((0, 1, -1), [group["echo"][1]]+[r["scores"][1] for r in group["rows"]]):
            jobs.append(dict(backend=group["backend"], profile=group["profile"], case=i,
                             params=CASES[i], sign=sign, out=baseline,
                             scene="weak" if sign else "echo"))
    if len(jobs) != 212:
        raise ValueError("extended coverage")
    if dry_run:
        return dict(views=len(jobs))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda r: trial(parent, root, san, r), jobs))
    rows = [v[0] for v in results[:128]]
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
    ext = []
    for j, group in enumerate(extensions):
        values = results[128+3*j:131+3*j]
        ext.append(extension(group["case"], CASES[group["case"]], values))
    ok = all(item["met"] for item in ext)
    return dict(met=ok and not regressions and restored == 2 and all(p["met"] for p in pairs),
                extension=ext,
                regressions=regressions, restored=restored, pairs=pairs, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
