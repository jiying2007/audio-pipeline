"""FE-F10-276. Necessary bounds on a common scale of the measured output change."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_sparse_pair import carriers, evidence, measure, packed, pinned, run, signals


def bounds(offset, slope, linear, quadratic):
    if slope <= 0 or quadratic <= 0:
        raise ValueError("unexpected direction or zero energy")
    return max(0., (.03-offset)/slope), min(32/3, max(0., -linear/quadratic))


def evaluate(parent, root, san, dry_run):
    base = evidence("269.results", "b41d46ba3606d2db87b0cac29277bc1d6afd890a25bb009727350873548ef9c8")
    twice = evidence("275.results", "7f48d2a0f49a1e5d85d19f4b0707e943d180f7bd59ef3e2d3cad824bc96739b1")["development"]["rows"]
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, base)
    if dry_run:
        return dict(views=2, controls=2)
    path = Path("mdfsan" if san else "mdf")/"f10_stream"
    records = []
    for scene, sign, index in (("echo", 1, 1), ("jump", -1, 2)):
        mic, ref, _ = signals(scene)
        target = sign*carriers()["harmonic"]
        target[201*160:210*160] = 0
        target[301*160:] = 0
        target[48000:] = np.rint(target[48000:]/4)
        a, b = [run(d/path, "call", packed(mic+target, ref)) for d in (parent, root)]
        e, f = [run(d/path, "call", packed(mic, ref)) for d in (parent, root)]
        if not np.array_equal(e["audio"][:, 3], f["audio"][:, 3]):
            raise ValueError("echo")
        normal, prior, current, pure = [y.astype(float) for y in
            (a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3], e["audio"][:, 3])]
        anchor = next(r for r in base["development"]["rows"] if r["batch"] == 265
                      and r["scene"] == scene and r["sign"] == sign
                      and r["length"] == 1 and r["backend"] == "mdf")
        row = twice[index]
        if (row["backend"], row["delay"], row["sign"]) != ("mdf", int(scene == "jump"), sign):
            raise ValueError("order")
        x = target[48000:63840].reshape(-1, 160)/32768
        diff = (current-prior)[301:]
        err = (prior-pure)[301:]-x
        power = np.sum(x*x)
        shift = np.sum((prior-normal)[301:]*x)/power
        slope = np.sum(diff*x)/power
        linear = 2*np.sum(err*diff)/power
        quad = np.sum(diff*diff)/power
        residual = [shift+2*slope-row["delta"],
                    2*linear+4*quad-row["windows"][1]["paired"]]
        if (abs(linear+quad-anchor["windows"][1]["paired"]) > 1e-10
                or abs(shift+slope-(measure(current, target, 0, 1)["late"]["projection"]
                       -measure(normal, target, 0, 1)["late"]["projection"])) > 1e-10):
            raise ValueError("reconstruction")
        records.append(dict(scene=scene, shift=shift, slope=slope, linear=linear,
                            quadratic=quad, twice_error=residual))
    u, v = records
    lower, upper = bounds(u["shift"], u["slope"], v["linear"], v["quadratic"])
    return dict(met=bool(lower > upper), lower=lower, upper=upper, records=records,
                close=bool(max(abs(x) for r in records for x in r["twice_error"]) <= 1e-5))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
