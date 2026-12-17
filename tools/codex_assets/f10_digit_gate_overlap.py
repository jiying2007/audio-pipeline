"""Diagnostic only. No hindsight cutoffs are persisted or used for inference."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_digit_release_sources import actions, clips, evaluate as replay
from f10_offset_history import design, extractor
from f10_release_waves import evidence


def evaluate(reference, parent, slow, fast, probe, coherence, support, archive, dry_run):
    prior = evidence("435.results", reference)["development"]
    args = ("ad2c9e90c6f2e5210086be32c2d2f1f2cb6bbb6b4984224fe80eb795966c42a7", parent, slow, fast, probe, coherence, support, archive, dry_run)
    if dry_run:
        return replay(*args)
    feature = extractor(coherence)
    lookup = {}
    for i, (digest, v) in enumerate(clips(archive)):
        for peak in (750, 3000):
            r = next(r for r in prior["rows"] if r["index"] == i and r["peak"] == peak)
            if digest != r["sha256"]:
                raise ValueError("source")
            lookup[hashlib.sha256((v*peak).tobytes()).digest()] = r["paired"]["fold"]
    if len(lookup) != 80:
        raise ValueError("nonunique voice")

    def inspect(pair, requests, mask, active, y, programs, quiet, cal, noise, start, v, speech, early):
        fold = lookup[hashlib.sha256(v.tobytes()).digest()]
        model = prior["models"][fold]
        z = design(feature.features(pair), 5) @ model["weights"]
        raw = np.logical_or.reduce(requests)
        allowed = z > model["threshold"]
        gated = actions(mask, *(r & allowed for r in requests))
        checked = [bool((raw & allowed)[speech].any()), bool(gated[speech].any()),
                   bool((raw & allowed)[early].any()), bool(gated[early].any())]
        flags = (raw, allowed, mask, raw & mask, raw & allowed, allowed & mask, raw & allowed & mask)
        def count(sl):
            return np.array([r[sl].sum() for r in flags])
        # A strict greater-than test needs to exceed every forbidden score.
        upper = []
        for source in (raw, np.ones_like(raw)):
            upper.append([z[source & speech].max(initial=-np.inf),
                          z[early][source[early]].max(initial=-np.inf),
                          z[early][(source & mask)[early]].max(initial=-np.inf)])
        return fold, checked, count(early), count(slice(early.stop, early.stop+30)), upper

    replayed = replay(*args, intervention=inspect)
    data = []
    for row, previous in zip(replayed["rows"], prior["rows"]):
        item = row.pop("paired")
        if (row != {k: v for k, v in previous.items() if k != "paired"}
                or item[0] != previous["paired"]["fold"] or item[1] != previous["paired"]["stats"][:4]):
            raise ValueError("baseline drift")
        data.append(item)
    if len(data) != 160:
        raise ValueError("coverage")
    groups = []
    for fold in range(4):
        subset = [item for item in data if item[0] == fold]
        if len(subset) != 40:
            raise ValueError("partition")
        early, late, upper = [np.array([r[k] for r in subset]) for k in (2, 3, 4)]
        cut = upper[:, :, 0].max(axis=0)
        bounds = (upper[:, :, 1:] > cut[:, None]).sum(axis=0)
        groups.append(dict(early=(early > 0).sum(axis=0).tolist(), late=(late > 0).sum(axis=0).tolist(),
                           early_hops=early.sum(axis=0).tolist(), late_hops=late.sum(axis=0).tolist(),
                           bounds=bounds.tolist()))
    return dict(folds=groups, totals={k: np.sum([g[k] for g in groups], axis=0).tolist()
                                    for k in groups[0]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
