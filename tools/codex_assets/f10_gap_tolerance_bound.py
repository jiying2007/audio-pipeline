"""FE-F10-393. Necessary scaling limits for monotone first-return decisions."""
import argparse
import json
from math import sqrt

import numpy as np

from f10_gap_agreement_range import bounds
from f10_window_grid import IDS, RATE, cases, digest, read


def crossing(predicted, observed, center):
    x, y, z = predicted@predicted, observed@observed, 2*(predicted@observed)
    if z <= 0 or (x-y*.99**2)*(x-y*1.01**2) <= 0:
        raise ValueError("non-monotonic")
    low, high = 151/256, 152/256
    if low <= center <= high:
        raise ValueError("already active")
    direction = 1 if (x > y) == (center < low) else -1
    def enabled(width):
        s = 1+direction*width
        return low <= float(np.float32(z*s/(x+y*s*s))) <= high
    if enabled(0) or not enabled(.01):
        raise ValueError("bracket")
    a, b = 0., .01
    for _ in range(48):
        mid = (a+b)/2
        if enabled(mid):
            b = mid
        else:
            a = mid
    boundary = np.float32(low if center < low else high)
    neighbor = np.nextafter(boundary, np.float32(center))
    threshold = (float(boundary)+float(neighbor))/2
    disc = sqrt(z*z-4*x*y*threshold**2)
    scale = (z-disc if x > y else z+disc)/(2*y*threshold)
    if enabled(a) or not enabled(b) or abs(scale-(1+direction*b)) > 1e-12:
        raise ValueError("root")
    return dict(direction=direction, lower=a, upper=b, root=float(scale))


def evaluate(gate_pin, result_pin, dry_run):
    events = read(391, gate_pin)["rows"]
    changed = [r for r in read(392, result_pin)["rows"] if r["active"]]
    prior = {(r["percent"], tuple(r["key"])): r for r in events}
    periods = {tuple(r["key"]): r["before"][0][0] for r in
               read(335, "b5055577b739e5593c193376e74f85f1ac4ea1ff9d9df4387bdaf8b3c2ef5678")["rows"]}
    history = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    hashes = {(int(p), tuple(r["key"])): r["clean"] for p, level in history.items() for r in level["rows"]}
    if len(changed) != 6 or len(prior) != 144:
        raise ValueError("coverage")
    if dry_run:
        return dict(changes=len(changed))
    source = {case["case"]: (int((case["window_sec"][0]-.5)*RATE), mic, ref)
              for case, _, mic, ref in cases(IDS)}
    rows = []
    for r in changed:
        k, level = tuple(r["key"]), r["percent"]
        case, ch, n = k
        lag = periods[k]
        start, mic, ref = source[case]
        w = slice(start, start+64000)
        pcm = np.column_stack((mic[w, ch].reshape(-1, 160), ref[w].reshape(-1, 160))).astype("=i2")
        pcm[200+n, 160:] = np.rint(pcm[200+n, 160:]*(level/100))
        if digest(pcm.tobytes()) != hashes[level, k]:
            raise ValueError("input")
        predicted = pcm[:200, 160:].astype(float).ravel()[-lag:][(np.arange(160)+160*n) % lag]
        observed = pcm[200+n, 160:].astype(float)
        gate = prior[level, k]["single"]
        if bounds(predicted, observed) != (gate["lo"], gate["center"], gate["hi"]):
            raise ValueError("interval")
        record = crossing(predicted, observed, gate["center"])
        rows.append(dict(key=k, percent=level, target=r["target"],
                         recovery_delta=r["recovery_delta"], **record))
    conflicts = []
    for r in rows:
        if r["target"] or r["recovery_delta"] <= 0:
            continue
        for t in rows:
            if (t["target"] and t["recovery_delta"] < 0 and t["direction"] == r["direction"]
                    and r["upper"] < t["lower"]):
                conflicts.append([t["key"], r["key"]])
    return dict(rows=rows, conflicts=conflicts)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("gate_pin")
    cli.add_argument("result_pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
