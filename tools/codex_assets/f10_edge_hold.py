"""Development screen for a mask-reset supplemental timer."""
import argparse
import hashlib
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import zlib

import numpy as np

from f10_joint_timer import evidence, labels, model, setups, sources, variants


from f10_trigger_interval import interval


def evaluate(coherence, support, pin, dry_run):
    models = {k: [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", k),
                  model(support, "da3eb04786af162da763d75161b5ff3da9635ce8778e48c4824bb4535416cf8d", 359, "77bdf8a39aa42ddb2aedbb4e532069a73c4ee518c3355242abf67a2015c2ae0a", k)]
              for k in (5, 13)}
    prior = evidence("414.results", pin)["development"]["rows"][:800]
    anchors = {(r["i"], r["off"]): r for r in prior}
    rows = evidence("374.results", "498b891930c22939a0d194aa9ae74490ed4b908303d4403fd8c3a5efafa15fd1")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    shifted = {(r["index"], r["offset"]): r["input"]
               for batch, key in [(366, "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8"), (369, "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de")]
               for r in evidence(f"{batch}.results", key)["development"]["rows"] if r["offset"]}
    if len({(r["i"], r["offset"]) for r in rows}) != len(rows) or len(rows) != 800:
        raise ValueError("coverage")
    if dry_run:
        return dict(count=len(rows), variants=20)
    setup, load = setups([]), sources()

    def trial(row):
        i, off, k = row["i"], row["offset"], row["k"]
        start, lead = row["start"], row["lead"]
        if off:
            r = original[i-136]
            quiet, cal, bg, noise, _, voices = setup[k, lead]
            voice = r["scale"]*voices[("original", "mid").index(r["kind"])]
            pair = bg.copy()
            pair[start:start+16000] += np.column_stack((voice, dict(variants(voice))[r["mode"]]))
            hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
            digest = hashlib.sha256(b"".join(bytes([1])+h.tobytes() for h in hops)).hexdigest()
            if digest != shifted[i, off]:
                raise ValueError("shift digest")
        else:
            pair, digest = load(i)
            if digest != inputs[i]["sha256"]:
                raise ValueError("input")
        code = np.frombuffer(zlib.decompress(bytes.fromhex(row["trace"])), "u1")
        mask = code >= 4
        speech, post = labels(start, lead)
        w = post[:20]
        scores, shadow = [], []
        for m, weights, cut in models[k]:
            x = m.features(pair)
            if not np.array_equal(x[:139], m.features(pair[:140*160])[:139]):
                raise ValueError("prefix")
            scores.append(x@weights > cut)
            reduced = weights.copy()
            reduced[8:12] = 0.
            shadow.append(x@reduced > cut)
        a, b = scores
        if not np.array_equal(2*a+b, code % 4):
            raise ValueError("requests")
        joint = shadow[0] & shadow[1]
        extra = joint & ~np.r_[False, joint[:-1]] & ~a & ~b
        pulse = extra & mask
        raw = a | b | extra
        initial = interval(mask, a & b, b, 18) | (a & mask)
        active = initial | pulse
        ref = anchors[i, off]
        result = [bool(raw[speech].any()), bool(active[speech].any()),
                  bool(raw[w].any()), bool(active[w].any())]
        if result != ref["new"][:4] or np.flatnonzero(active ^ initial).tolist() != ref["changed"]:
            raise ValueError("414 drift")
        focus = result[3] and not ref["old"][3]
        age = 0
        ages = []
        for allowed, fire in zip(mask, extra):
            age = 0 if not allowed else 1 if fire else min(age+1, 21) if age else 0
            ages.append(age)
        ages = np.array(ages)
        idx = np.arange(len(mask))
        last = np.maximum.accumulate(np.where(pulse, idx, -1))
        reset = np.maximum.accumulate(np.where(~mask, idx, -1))
        vector = np.where(last > reset, np.minimum(idx-last+1, 21), 0)
        if not np.array_equal(ages, vector):
            raise ValueError("timer")
        trials = []
        for length in range(1, 21):
            current = initial | ((ages > 0) & (ages <= length))
            if np.any(active & ~current) or (length == 1 and not np.array_equal(active, current)):
                raise ValueError("lost action")
            added = current & ~active
            trials.append([int(current[speech].any()), int(current[w].any()),
                           int(added[post].sum()) if focus else 0, int(added.any()), int(added.sum())])
        return focus, trials

    with ThreadPoolExecutor(max_workers=4) as pool:
        focus, results = zip(*pool.map(trial, rows))
    if sum(focus) != 40:
        raise ValueError("target")
    sweep = [dict(length=i+1, speech=d[0], timely=d[1], post=d[2], changed=d[3], hops=d[4])
             for i, d in enumerate(np.sum(results, axis=0).tolist())]
    eligible = [r for r in sweep if r["speech"] == 0 and r["timely"] >= 328 and r["post"]]
    return dict(sweep=sweep, selected=min(eligible, key=lambda r: (-r["post"], r["length"]), default=None))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
