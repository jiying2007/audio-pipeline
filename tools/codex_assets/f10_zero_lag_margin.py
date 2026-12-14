"""Development-only alignment test on the first complete reference frame."""
import argparse
import json

import numpy as np

from f10_half_agreement import observations


def margin(p, r):
    center = r[3:-3]
    norm = center @ center
    scores = []
    for i in range(7):
        window = p[i:i+len(center)]
        energy = norm * (window @ window)
        if energy <= 0:
            return None
        scores.append(float((center @ window) / np.sqrt(energy)))
    return scores[3] - max(scores[:3] + scores[4:])


def evaluate(gate_pin, conflict_pin, dry_run):
    events = list(observations(gate_pin, conflict_pin, dry_run))
    if dry_run:
        return dict(views=144)
    impulse = np.zeros(160)
    impulse[80] = 1.
    if (margin(impulse, impulse) != 1 or margin(impulse, np.roll(impulse, 2)) != -1
            or margin(impulse, impulse*0) is not None or margin(impulse*0, impulse) is not None):
        raise ValueError("calibration")
    seen, rows = {}, []
    for k, level, name, gate, target, p, r in events:
        score = margin(p, r)
        key = (k[0], k[2], level, name)
        if score != margin(p, r*2) or seen.setdefault(key, score) != score:
            raise ValueError("reference")
        if gate["active"] and not gate["prior"]:
            rows.append(dict(key=k, percent=level, branch=name, target=target, margin=score))
    if len(events) != 288 or len(seen) != 144 or len(rows) != 6 or sum(r["target"] for r in rows) != 4:
        raise ValueError("coverage")
    good = [r["margin"] for r in rows if r["target"]]
    bad = [r["margin"] for r in rows if not r["target"] and r["margin"] is not None]
    feasible = None not in good and min(good) >= 0 and (not bad or min(good) > max(bad))
    return dict(rows=rows, feasible=feasible)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("gate_pin")
    cli.add_argument("conflict_pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
