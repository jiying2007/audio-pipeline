"""FE-F10-326. Exhaustive integer-length check on frozen cross-background spans."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

from f10_cross_background_bank import LENGTHS, assess, basis, evidence, labels, mid, render, setups, sources


def evaluate(base, dry_run):
    arm = [base, Path(str(base)+"san")]
    if [sha256(p.read_bytes()).hexdigest() for p in arm] != [
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252"]:
        raise ValueError("program drift")
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    prior = evidence("325.results", "97e8b6f441b5a576aec06419b41b10fcd301821d362afb4811f97bb0b4f708a2")["development"]["rows"]
    if len(prior) != 21:
        raise ValueError("views")
    if dry_run:
        return dict(views=len(prior))
    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    load = sources()
    unique, rows = {}, []
    for old in prior:
        i = old["index"]
        pair, key = load(i)
        y, digest = render(arm, quiet, cal, pair)
        if inputs[i]["sha256"] != key or key != digest:
            raise ValueError("identity")
        start = inputs[i]["start"]
        voice, post = labels(start, True)
        active = y[:, 160] != 0
        speech = np.flatnonzero(voice & active)
        spans = np.asarray(old["spans"])
        if (speech.tolist() != old["speech"] or len(spans) != len(speech)+50
                or spans.min() < 0 or spans.max() > 100):
            raise ValueError("mask or span")
        v, q = spans[:-50], spans[-50:]
        safe = int(v.min())
        window = slice(start+16000, start+24000)
        z = mid(y[:, :160].ravel()[window].astype(float))
        ref = np.linalg.norm(mid(noise[window, 0]))
        steps = -.5*mid(basis(pair, window.start, post))
        largest = active[post] & (q < safe)
        low, db = assess(z, ref, steps*largest[:, None])
        excluded = bool(not largest[:20].any() or low > 1)
        passed = []
        for n in range(1, 101):
            errors = int((v < n).sum())
            allow = active[post] & (q < n)
            timely = bool(allow[:20].any())
            if (errors == 0) != (n <= safe) or (not errors and (allow & ~largest).any()):
                raise ValueError("boundary")
            if n in LENGTHS or (not errors and timely):
                value = assess(z, ref, steps*allow[:, None])[1]
                if n in LENGTHS:
                    old_value = old["results"][str(n)]
                    if (errors != old_value["errors"] or timely != old_value["timely"]
                            or abs(value-old_value["db"]) > 1e-10):
                        raise ValueError("frozen scores")
                if not errors and timely and value >= 3:
                    passed.append(n)
        if excluded and passed:
            raise ValueError("invalid exclusion")
        data = dict(safe=safe, timely=bool(largest[:20].any()), lower_ratio=low,
                    full_db=db, excluded=excluded, passed=passed)
        if unique.setdefault(key, data) != data:
            raise ValueError("duplicate")
        rows.append(dict(index=i, **data))
    if len(unique) != 18:
        raise ValueError("input count")
    values = list(unique.values())
    counts = [sum(n in r["passed"] for r in values) for n in range(1, 101)]
    return dict(met=max(counts) == 18, shared_safe=min(r["safe"] for r in values),
                timely=sum(r["timely"] for r in values), excluded=sum(r["excluded"] for r in values),
                feasible=sum(bool(r["passed"]) for r in values), passed_counts=counts, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
