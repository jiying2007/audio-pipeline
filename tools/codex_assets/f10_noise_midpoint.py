"""FE-F10-244. Equal linear-power blend with anchored input and error checks."""
import argparse
from collections import defaultdict
import json

import numpy as np

from f10_spatial_noise import RATE, check, db, estimate, evidence, setups, sources


def midpoint(power):
    if not np.isfinite(power).all() or np.any(power < 0):
        raise ValueError("invalid power")
    return power.mean(axis=-1)


def evaluate(dry_run):
    check()
    if not np.array_equal(midpoint(np.array([[0, 0], [2, 2], [4, 0]])), [0, 2, 2]):
        raise ValueError("blend")
    old = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]
    hard = {r["index"] for r in evidence("242.results", "90daccbf9ac8fd8340a6be205e683e37b0a500dfd41ee99811435153ba1f0e34")["development"]["rows"] if r["missed"]}
    if dry_run:
        return dict(views=len(old["rows"]), hard=len(hard))
    load = sources()
    fixtures = setups([])
    target = {k: db(estimate(fixtures[k, 0][3])[:, :, :1]) for k in (5, 13)}
    seen, rows, groups = set(), [], defaultdict(list)
    for i, r in enumerate(old["rows"]):
        pair, key = load(i)
        if r["index"] != i or key != r["sha256"]:
            raise ValueError("identity")
        base = estimate(pair)
        start = r["start"]
        post = (start+RATE+159)//160+1
        windows = (slice((start+159)//160+1, (start+RATE)//160), slice(post, post+20))
        estimates = np.concatenate((base, midpoint(base)[..., None]), axis=2)
        error = db(estimates)-target[r["case"]]
        mae = np.stack([np.abs(error[w]).mean(axis=0) for w in windows])
        bias = np.stack([error[w].mean(axis=0) for w in windows])
        if mae[..., :2].tolist() != r["mae"]:
            raise ValueError("frozen score")
        stats = (mae[..., [0, 2]], bias)
        if key not in seen:
            groups[str(r["case"])].append(stats)
            seen.add(key)
        if i in hard:
            groups["hard"].append(stats)
        rows.append(dict(index=i, mae=mae[..., 2].tolist(), bias=bias[..., 2].tolist()))
    if len(rows) != 648 or len(seen) != 640 or len(groups["hard"]) != 21:
        raise ValueError("coverage")
    summary = {}
    for k, v in groups.items():
        scores, biases = zip(*v)
        summary[k] = dict(n=len(v), mae=np.mean(scores, axis=0).tolist(),
                          bias=np.mean(biases, axis=0).tolist())
    changes = np.array([summary[k]["mae"] for k in ("5", "13")])
    delta = changes[..., 1]-changes[..., 0]
    return dict(met=bool(np.all(delta <= 0) and np.any(delta[:, 0] < 0)),
                unique=len(seen), summary=summary, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(cli.parse_args().dry_run), allow_nan=False))
