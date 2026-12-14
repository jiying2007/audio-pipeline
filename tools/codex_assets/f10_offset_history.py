"""Development-only single-model speech offset screen."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from f10_release_transfer import labels
from f10_release_waves import evidence, model, sources
from f10_trigger_interval import interval


def rows(batch, pin):
    return evidence(f"{batch}.results", pin)["development"]["rows"]


def extractor(path):
    return model(path, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                 319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", 5)[0]


def design(x, lag):
    if not lag:
        return x
    diff = np.zeros_like(x)
    diff[..., lag:, :] = x[..., lag:, :] - x[..., :-lag, :]
    return np.concatenate((x, diff), axis=-1)


def pulse(scores, threshold):
    high = scores > threshold
    out = high.copy()
    out[..., 1:] &= ~high[..., :-1]
    return out


def fit(x, speech, window):
    a, b = x[speech], x[window]
    cov = (np.cov(a.T)+np.cov(b.T))*.5
    weights = np.linalg.solve(cov + .01*np.trace(cov)/len(cov)*np.eye(len(cov)),
                              b.mean(0)-a.mean(0))
    scores = x @ weights
    ceiling = float(scores[speech].max())
    return scores, weights, ceiling + 1.e-6*max(1., abs(ceiling))


def evaluate(focus, reference, path, dry_run):
    feature = extractor(path)
    cohort = {r["i"] for r in rows(426, focus)}
    traces = [r for r in rows(374, reference) if not r["offset"]]
    inputs = rows(243, "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")
    def original(n, pin):
        return {r["i"]: r for r in rows(n, pin) if not r["off"]}
    edges = original(414, "fe941d9f2da3ebbd10882e9201fc6c9b2d61e4ad0be8036b1ca63f2fa8a90664")
    holds = original(416, "e4d228f47260d916a6936f279cd7208dbd563940069781cf518beaa75d9a6c80")
    guard = original(424, "5ca9eb4ae9894e157370fcf8eca7e3e2db83d595f7d3e2ee8d3d3cda8f1eb503")
    check = original(425, "c67077b9891416bb39e9d3d7d6e0ff348d757ab2f91bc08233cb1896ef9da38b")
    if (len(traces) != 640 or len(cohort) != 8 or set(holds) != {r["i"] for r in traces}
            or not cohort <= holds.keys() or any(r["action_diff"] for r in check.values())):
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(traces))
    load = sources()
    ids, data, seen = [], [], set()
    for r in traces:
        i = r["i"]
        pair, digest = load(i)
        if digest in seen or digest != inputs[i]["sha256"]:
            raise ValueError("identity")
        seen.add(digest)
        x = feature.features(pair)
        if not np.array_equal(x[:139], feature.features(pair[:140*160])[:139]):
            raise ValueError("prefix")
        bits = np.frombuffer(zlib.decompress(bytes.fromhex(r["trace"])), "u1")
        mask, a, b = bits >> 2, (bits & 2) != 0, (bits & 1) != 0
        active = interval(mask, a & b, b, 18) | (a & (mask > 0))
        for row in (edges[i], holds[i]):
            active[row["changed"]] ^= True
        allowed = mask > 0
        if i in guard:
            changed = guard[i]["hops"]
            if allowed[changed].any() or i not in check:
                raise ValueError("guard")
            allowed[changed] = True
        speech, post = labels(r["start"], r["lead"])
        early = np.zeros(len(x), bool)
        early[post[:20]] = True
        late = np.zeros(len(x), bool)
        late[post] = True
        raw, err, request, action, _ = holds[i]["new"]
        if (err or active[speech].any() or action != active[early].any()
                or (active & ~allowed).any()):
            raise ValueError("action drift")
        data.append((x, speech, early, late, allowed, active, request, action))
        ids.append(i)
    x, speech, early, late, allowed, active, request, action = map(np.array, zip(*data))
    candidates = []
    for lag in (0, 2, 5, 10, 20, 40, 80):
        scores, weights, threshold = fit(design(x, lag), speech, early)
        hits = pulse(scores, threshold)
        prefix = pulse(design(x[:, :139], lag) @ weights, threshold)
        if not np.array_equal(hits[:, :139], prefix) or not np.isfinite(scores).all():
            raise ValueError("score prefix")
        added = hits & allowed & ~active
        gained = np.any(added & early, axis=1) & ~action
        requests = np.any(hits & early, axis=1) & ~request
        rank = [int(gained.sum()), int(requests.sum()), int((added & late).sum())]
        candidates.append(dict(lag=lag, weights=weights.tolist(), threshold=threshold,
                               rank=rank, speech=int((hits & speech).sum()),
                               actions=int(added.sum()), pulses=int(hits.sum()),
                               focus=[i for i, gain in zip(ids, gained) if i in cohort and gain],
                               digest=hashlib.sha256(hits.tobytes()).hexdigest()))
    eligible = [r for r in candidates if not r["speech"] and r["rank"][0]]
    return dict(candidates=candidates, selected=max(eligible, key=lambda r: r["rank"], default=None))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("focus")
    parser.add_argument("reference")
    parser.add_argument("path", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
