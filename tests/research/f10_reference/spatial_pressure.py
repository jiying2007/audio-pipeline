"""ONLINE-21 history wrap and high-amplitude differential tests."""
import argparse
import json
from pathlib import Path

import numpy as np

from spatial_compare import checks, compare, process
from online import RATE, estimate, observation, run, spectrum


def margin(base, packed):
    tone = np.tile([0., 1., 0., -1.], 310*40)
    active = np.ones(311, bool)
    rows = []
    for peak in (128, 1024, 8192, 32767):
        x = np.column_stack((peak*tone, -32767*tone))
        quiet = estimate(observation(x[:RATE], spectrum, "mean"), "mean")
        ref = run(x, active, quiet, "mean")
        row = dict(peak=peak)
        for name, builds in (("base", base), ("packed", packed)):
            err = abs(process(builds, x, active, quiet)-ref)
            row[name] = dict(max_abs=float(err.max()), steady=float(err[150*160:300*160].max()),
                             numerical=bool(err.max() <= .1))
        rows.append(row)
    return rows


def pressure(base, packed):
    plain = [checks(p) for p in base]
    sizes = [checks(p) for p in packed]
    if plain != [64720, 64720] or sizes[0] != sizes[1]:
        raise ValueError("unexpected storage budget")
    storage_met = plain[0]-sizes[0] >= 12288
    rng = np.random.RandomState(2121)
    n = 2048*160
    tone = np.tile([0., 32767., 0., -32767.], n//4)
    flags = np.ones(2049, bool)
    quiet = np.zeros(161)
    levels = np.repeat(np.array([[32767., 32.], [1., 32767.], [32767., 32767.], [0., 0.]]),
                       n//4, axis=0)
    varying = np.rint(rng.uniform(-1., 1., (n, 2))*levels)
    rows = {}
    for scene, pair in (("opposite", np.column_stack((tone, -tone))),
                        ("same", np.column_stack((tone, tone))),
                        ("single", np.column_stack((tone, np.zeros(n)))),
                        ("varying", varying)):
        a, before = compare(base, pair, flags, quiet)
        b, after = compare(packed, pair, flags, quiet)
        rows[scene] = dict(base=before, packed=after, difference=float(np.max(abs(a-b))))
    extra = margin(base, packed)
    result = dict(plain=plain, packed=sizes, rows=rows, margin=extra,
                  met=all(r[k]["numerical"] for r in [*rows.values(), *extra] for k in ("base", "packed")))
    if not storage_met:
        result.update(storage_met=False, met=False)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path, nargs=4)
    paths = parser.parse_args().builds
    for i, build in enumerate(paths):
        flags = (build/"CMakeCache.txt").read_text().splitlines()
        if ("F10_PACKED_POWER:BOOL="+("ON" if i>=2 else "OFF") not in flags
                or "AP_AEC_BACKEND:STRING="+("MDF" if i%2 == 0 else "NLMS") not in flags):
            raise ValueError("build mismatch")
    probes = [p/"f10_spatial" for p in paths]
    result = pressure(probes[:2], probes[2:])
    print(json.dumps(result, allow_nan=False))
    if result.get("storage_met") is False:
        raise SystemExit("original 12288-byte saving not met")
