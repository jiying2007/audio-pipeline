"""FE-F10-246. Balance-aware four-band noise estimate."""
import argparse
from collections import defaultdict
import json

import numpy as np

from f10_noise_midpoint import RATE, check, db, estimate, evidence, midpoint, setups, sources


def balanced(pair, power):
    # Reuse the frozen estimator on swapped channels to expose the other diagonal.
    p0 = power[..., 0]
    p1 = estimate(pair[:, ::-1])[..., 0]
    total = p0+p1
    w = np.divide(np.minimum(p0, p1), total, out=np.zeros_like(total), where=total > 0)
    return (1-w)*p0 + w*power[..., 1]


def check_balance():
    check()
    x = np.random.default_rng(246).normal(size=32*160)
    for y in (x, -x, x*0):
        pair = np.column_stack((x, y))
        p = estimate(pair)
        ref = midpoint(p) if y.any() else p[..., 0]
        if not np.array_equal(balanced(pair, p), ref):
            raise ValueError("equal or single-channel power")
    if balanced(pair*0, estimate(pair*0)).any():
        raise ValueError("silence")
    pair[:, 1] = np.roll(x, 3)
    cut = pair[:160*20]
    if not np.array_equal(balanced(cut, estimate(cut)), balanced(pair, estimate(pair))[:20]):
        raise ValueError("future leakage")


def evaluate(dry_run, candidate=balanced):
    check_balance()
    old = evidence("244.results", "67487e141e5e58f3cc563474420963026f90f87f2960891b1cc058eb25a46ebc")["development"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    hard = {r["index"] for r in evidence("242.results", "90daccbf9ac8fd8340a6be205e683e37b0a500dfd41ee99811435153ba1f0e34")["development"]["rows"] if r["missed"]}
    if len(inputs) != 648 or len(old["rows"]) != 648 or len(hard) != 21:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(inputs))
    load = sources()
    fixtures = setups([])
    targets = {k: db(estimate(fixtures[k, 0][3])[..., 0]) for k in (5, 13)}
    seen, rows, groups = set(), [], defaultdict(list)
    for i, r in enumerate(inputs):
        pair, key = load(i)
        if key != r["sha256"] or old["rows"][i]["index"] != i:
            raise ValueError("input drift")
        power = estimate(pair)
        start = r["start"]
        post = (start+RATE+159)//160+1
        windows = (slice((start+159)//160+1, (start+RATE)//160), slice(post, post+20))
        target = targets[r["case"]]

        def score(y):
            error = np.abs(db(y)-target)
            return np.stack([error[w].mean(axis=0) for w in windows])

        y = candidate(pair, power)
        if not np.isfinite(y).all() or np.any(y < 0) or np.any(y > power[..., 0]*(1+1e-12)):
            raise ValueError("power increased")
        if score(midpoint(power)).tolist() != old["rows"][i]["mae"]:
            raise ValueError("midpoint drift")
        mae = score(y)
        values = np.stack((np.array(r["mae"])[..., 0], mae), axis=-1)
        if key not in seen:
            groups[str(r["case"])].append(values)
            seen.add(key)
        if i in hard:
            groups["hard"].append(values)
        rows.append(dict(index=i, mae=mae.tolist()))
    if len(seen) != 640:
        raise ValueError("identity")
    summary = {k: dict(n=len(v), mae=np.mean(v, axis=0).tolist()) for k, v in groups.items()}
    new, previous = [np.array([s[k]["mae"] for k in ("5", "13")])
                     for s in (summary, old["summary"])]
    delta = new[..., 1]-new[..., 0]
    return dict(met=bool(np.all(delta <= 0) and np.any(delta[:, 0] < 0)),
                losses_vs_244=int(np.sum(new[..., 1] > previous[..., 1])),
                summary=summary, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(cli.parse_args().dry_run), allow_nan=False))
