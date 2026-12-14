"""Causal persistence of the supplemental two-detector request."""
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
    baseline = evidence("411.results", pin)["development"]["results"][16]
    margins = {(r["i"], r["offset"]): r["margins"] for r in
               evidence("375.results", "26befb4441fdbfc0bf62a6e584a4e4bbe2c335bae70589c35a927fb418e7053c")["development"]["rows"]}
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
        good = w[mask[w]]
        target = row["mode"] == "absent" and bool(row["open"])
        scores, bands, peaks = [], [], []
        for j, (m, weights, cut) in enumerate(models[k]):
            x = m.features(pair)
            if not np.array_equal(x[:139], m.features(pair[:140*160])[:139]):
                raise ValueError("prefix")
            full = x@weights-cut
            if not np.isfinite(full).all():
                raise ValueError("score")
            parts = (x*weights).reshape(len(x), 4, 4).sum(axis=2)
            if len(good):
                t = int(good[np.argmax(full[good])])
                if full[t] != margins[i, off][2][j]:
                    raise ValueError("peak")
                if target:
                    peaks.append(dict(hop=t, margin=float(full[t]), bands=parts[t].tolist()))
            scores.append(full > 0)
            for level in (16,):
                remove = weights.copy()
                remove[8:12] *= 1-level/16
                direct = x@remove-cut
                if not np.allclose(direct, full-parts[:, 2]*level/16, atol=1e-11, rtol=0):
                    raise ValueError("additivity")
                bands.append(direct > 0)
        if not np.array_equal(2*scores[0]+scores[1], code % 4):
            raise ValueError("baseline")
        def stats(a, b):
            raw = a | b
            active = interval(mask, a & b, b, 18) | (a & mask)
            return [bool(raw[speech].any()), bool(active[speech].any()), bool(raw[w].any()),
                    bool(raw[good].any()), bool(active[w].any()), bool((speech & raw & (code % 4 == 0)).any())]
        base = stats(*scores)
        if base[0] != bool(row["errors"]) or base[1] or base[4] != (row["mode"] == "direct"):
            raise ValueError("anchor")
        a, b = scores
        held = interval(mask, a & b, b, 18)
        active = held | (a & mask)
        out = []
        joint = bands[0] & bands[1]
        age = np.zeros(len(joint), dtype=int)
        count = 0
        for pos, flag in enumerate(joint):
            count = min(20, count+1) if flag else 0
            age[pos] = count
        for length in range(1, 21):
            window = np.lib.stride_tricks.sliding_window_view(np.pad(joint, (length-1, 0)), length)
            if not np.array_equal(window.all(axis=1), age >= length):
                raise ValueError("duration")
            extra = ~a & ~b & (age >= length)
            augmented = a | extra
            action = interval(mask, augmented & b, b, 18) | (augmented & mask)
            if not np.array_equal(action, active | (mask & extra)):
                raise ValueError("action drift")
            out.append(stats(augmented, b))
        return [base]+out, peaks

    with ThreadPoolExecutor(max_workers=4) as pool:
        values, peaks = zip(*pool.map(trial, rows))
    data = np.array(values, dtype=bool)
    focus = np.array([bool(p) for p in peaks])
    if focus.sum() != 252:
        raise ValueError("target")
    base = data[:, 0]
    results = []
    for j in range(20):
        current = data[:, j+1]
        def group(select):
            a, b = base[select], current[select]
            return dict(false=int(b[:, 0].sum()), added=int((b[:, 0] & ~a[:, 0]).sum()),
                        error=int(b[:, 1].sum()), timely=int(b[:, 2].sum()),
                        direct=int(b[:, 3].sum()), hit=int(b[:, 4].sum()),
                        lost=int((a[:, 4] & ~b[:, 4]).sum()), gained=int((~a[:, 4] & b[:, 4]).sum()),
                        rescued=int((focus & select & current[:, 4]).sum()))
        item = dict(length=j+1, new_error_views=int(current[:, 5].sum()), total=group(np.ones(len(rows), bool)))
        for k in (5, 13):
            item[str(k)] = group(np.array([r["k"] == k for r in rows]))
        if j == 0 and {k: v for k, v in item.items() if k != "length"} != {
                k: v for k, v in baseline.items() if k != "level"}:
            raise ValueError("baseline endpoint")
        results.append(item)
    eligible = [r for r in results if r["total"]["rescued"] and not r["new_error_views"]
                and not any(r["total"][k] for k in ("error", "lost", "added"))]
    eligible.sort(key=lambda r: (-r["total"]["rescued"], r["length"]))
    return dict(results=results, selected=eligible[0] if eligible else None)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
