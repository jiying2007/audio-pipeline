"""FE-F10-375. Upper bounds for direct releases from two scalar scores."""
import argparse
import hashlib
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import zlib

import numpy as np

from f10_joint_timer import evidence, labels, model, setups, sources, variants


def corpus(coherence, support, pin, dry_run):
    models = {k: [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", k),
                  model(support, "da3eb04786af162da763d75161b5ff3da9635ce8778e48c4824bb4535416cf8d", 359, "77bdf8a39aa42ddb2aedbb4e532069a73c4ee518c3355242abf67a2015c2ae0a", k)]
              for k in (5, 13)}
    rows = evidence("374.results", pin)["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    shifted = {(r["index"], r["offset"]): r["input"]
               for batch, key in [(366, "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8"), (369, "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de")]
               for r in evidence(f"{batch}.results", key)["development"]["rows"] if r["offset"]}
    if len({(r["i"], r["offset"]) for r in rows}) != len(rows) or len(rows) != 800:
        raise ValueError("coverage")
    if dry_run:
        return rows, None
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
        scores = []
        for m, w, cut in models[k]:
            x = m.features(pair)
            if not np.array_equal(x[:139], m.features(pair[:140*160])[:139]):
                raise ValueError("prefix")
            scores.append(x@w-cut)
        scores = np.column_stack(scores)
        if not np.isfinite(scores).all() or not np.array_equal(
                2*(scores[:, 0] > 0)+(scores[:, 1] > 0), code % 4):
            raise ValueError("request")
        speech, post = labels(start, lead)
        w = post[:20]
        def peak(select):
            data = scores[select]
            return data.max(axis=0) if len(data) else np.full(2, -np.inf)
        return peak(speech), peak(speech & mask), peak(w[mask[w]])
    with ThreadPoolExecutor(max_workers=4) as pool:
        return rows, np.array(list(pool.map(trial, rows)))


def evaluate(coherence, support, pin, dry_run):
    rows, peaks = corpus(coherence, support, pin, dry_run)
    if dry_run:
        return dict(count=len(rows))
    base = np.array([r["mode"] == "direct" for r in rows])
    if not np.array_equal(base, (peaks[:, 2] > 0).any(axis=1)):
        raise ValueError("direct")
    results = []
    for k in (5, 13):
        group = np.array([r["k"] == k for r in rows])
        shift = np.array([bool(r["offset"]) for r in rows])
        for channel in (0, 1):
            for include in (False, True):
                cut = peaks[group & (include | ~shift), channel].max(axis=0)
                hit = peaks[:, 2] > cut
                either = hit.any(axis=1)
                bad = (peaks[:, channel] > cut).any(axis=1)
                if bad[group & (include | ~shift)].any():
                    raise ValueError("threshold")
                def stats(s):
                    return dict(n=int(s.sum()), individual=hit[s].sum(axis=0).tolist(),
                                union=int(either[s].sum()), gained=int((either & ~base & s).sum()),
                                lost=int((base & ~either & s).sum()), error=int(bad[s].sum()))
                results.append(dict(k=k, masked=bool(channel), include=include,
                                    cut=[float(v) if np.isfinite(v) else None for v in cut],
                                    original=stats(group & ~shift), shifted=stats(group & shift)))
    return dict(bounds=results, rows=[dict(i=r["i"], offset=r["offset"],
                margins=[[float(x) if np.isfinite(x) else None for x in p] for p in a])
                for r, a in zip(rows, peaks)])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
