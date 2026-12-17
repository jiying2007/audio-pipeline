"""FE-F10-340. Count common contiguous correction intervals; never export a lookup."""
from itertools import combinations

import numpy as np

from f10_partition_stress import deviation, paired, read


def prefix(a, b, norm):
    terms = ((b-a)*(b+a)).ravel()[:767]/norm
    if not np.isfinite(terms).all() or np.abs(terms).sum() > 2:
        raise ValueError("unstable normalized sums")
    return np.r_[np.longdouble(0), terms.astype(np.longdouble).cumsum()]


def screen(views):
    frozen = read(339, "0439c92d8f187b444a320ccd3f7ef3bcdd8ca69febfc8e7ad16c88ddcccd61f6")
    if [v["record"] for v in views] != [dict(r, key=tuple(r["key"])) for r in frozen["views"]]:
        raise ValueError("339 reproduction")
    lo, hi = np.triu_indices(768, 1)
    if len(lo) != 294528 or np.any(lo >= hi) or (lo[-1], hi[-1]) != (766, 767):
        raise ValueError("interval enumeration")
    if prefix(np.ones(767), np.ones(767), 767).any():
        raise ValueError("tie")

    def evaluate(v, mask):
        a, b, target, zero = v["audio"]
        y = a.copy()
        y[:800][mask] = b[:800][mask]
        db = deviation(target, zero, y, slice(None))["delta_db"]
        worse = beyond = 0
        for before, after, x, out in v["pairs"]:
            z = before.copy()
            z.ravel()[mask] = after.ravel()[mask]
            worse += int(paired(z, x)["error"] > paired(before, x)["error"])
            beyond += int(out.ravel()[mask].sum())
        return db, worse, beyond

    def accepted(v, result):
        db, worse, beyond = result
        return db < v["record"]["baseline"] and not worse and not beyond

    by_key = {}
    frames = {}
    for v in views:
        a, b, target, zero = v["audio"]
        key = v["record"]["key"]
        norm = ((a-target)**2).sum()
        columns = [prefix(a-target, b-target, norm)]
        for before, after, x, out in v["pairs"]:
            if out.any():
                raise ValueError("339 ULP check")
            columns.append(prefix(before-x, after-x, (x*x).sum()))
        ok = np.ones(len(lo), dtype=bool)
        for col in columns:
            ok &= col[hi]-col[lo] <= 1e-12
        by_key[key] = ok
        for r in v["record"]["segments"]:
            start, stop = 160*r["lo"], min(767, 160*r["hi"])
            mask = np.zeros(800, dtype=bool)
            mask[start:stop] = True
            result = evaluate(v, mask)
            if result != (r["recovery"], r["worse"], r["beyond"]):
                raise ValueError("segment drift")
            index = start*(1535-start)//2 + stop-start-1
            if (lo[index], hi[index]) != (start, stop) or (accepted(v, result) and not ok[index]):
                raise ValueError("false exclusion")
        frames[key] = set()
        for count in range(1, 6):
            for indices in combinations(range(5), count):
                mask = np.repeat(np.isin(np.arange(5), indices), 160)
                if accepted(v, evaluate(v, mask)):
                    frames[key].add(indices)
    common = np.logical_and.reduce(list(by_key.values()))
    passed = 0
    for i in np.flatnonzero(common):
        mask = np.zeros(800, dtype=bool)
        mask[lo[i]:hi[i]] = True
        checks = [accepted(v, evaluate(v, mask)) for v in views]
        passed += int(all(checks))
    cases = []
    for case in sorted({k[0] for k in by_key}):
        keys = [k for k in by_key if k[0] == case]
        if len(keys) != 2:
            raise ValueError("channel coverage")
        cases.append(dict(case=case, upper=int(np.logical_and.reduce([by_key[k] for k in keys]).sum()),
                          frame_masks=len(set.intersection(*(frames[k] for k in keys)))))
    return dict(met=bool(passed), intervals=len(lo), common_upper=int(common.sum()),
                common_pass=passed, common_frame_masks=len(set.intersection(*frames.values())),
                cases=cases, views=[dict(key=k, upper=int(v.sum()), frame_masks=len(frames[k]))
                                    for k, v in by_key.items()])
