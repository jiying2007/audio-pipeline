"""FE-F10-356. Necessary causal history for dual-mic disagreement decisions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_release_history import history
from f10_release_waves import evidence, model, render, setups, sources


def fixtures(base, coherence, clipped, pin):
    programs = [base, Path(str(base)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != [
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252"]:
        raise ValueError("program drift")
    models = {k: [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", k),
                  model(clipped, "956ef628b3ebd6a4a63f4c9ca477b0c4fa6302bd72a87836e32b95a8c2b61789",
                        328, "acc62ff7a5d97e294dbfc70479dbcfd9d3956aa5ed2bbc30fc9b8ef7c9a14605", k)] for k in (5, 13)}
    rows = evidence("354.results", pin)["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    hard = evidence("328.results", "acc62ff7a5d97e294dbfc70479dbcfd9d3956aa5ed2bbc30fc9b8ef7c9a14605")["development"]["hard"]
    by_key = {inputs[r["index"]]["sha256"]: r["index"] for r in rows}
    ids = [by_key[inputs[r["index"]]["sha256"]] for r in hard]
    if len(rows) != 640 or len(by_key) != 640 or len(ids) != 21:
        raise ValueError("coverage")
    return programs, models, rows, inputs, original, ids


def replay(args):
    programs, models, rows, inputs, original, _ = args
    setup, load = setups([]), sources()

    def trial(r):
        i, k = r["index"], r["background"]
        pair, key = load(i)
        lead = 1 if i < 136 else original[i-136]["lead"]
        quiet, cal = setup[k, lead][:2]
        frames, digest = render(programs, quiet, cal, pair)
        if key != digest or key != inputs[i]["sha256"] or k != inputs[i]["case"]:
            raise ValueError("identity")
        mask = frames[:, 160].astype("u1")
        bits = 4*mask
        for name, flag, (mod, weights, cutoff) in zip(("old", "new"), (2, 1), models[k]):
            speech, post = mod.labels(inputs[i]["start"], lead)
            x = mod.features(pair)
            if not np.array_equal(x[:159], mod.features(pair[:160*160])[:159]):
                raise ValueError("prefix")
            request = x@weights > cutoff
            selected = request & (mask != 0)
            if (r[name]["error"] != int(selected[speech].sum())
                    or r[name]["hit"] != bool(selected[post[:20]].any())
                    or r[name]["false"] != bool(request[speech].any())
                    or r[name]["timely"] != bool(request[post[:20]].any())):
                raise ValueError("decision drift")
            bits |= request.astype("u1")*flag
        old = (bits >= 4) & ((bits & 2) != 0)
        add = (bits >= 4) & ((bits & 3) == 1)
        if old[speech].any():
            raise ValueError("unsafe baseline")
        return i, (bits.tobytes(), speech, post, old, add)

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(trial, rows))


def evaluate(base, coherence, clipped, pin, dry_run):
    args = fixtures(base, coherence, clipped, pin)
    if history(b"abc", 0, 2) != b"\xffa" or history(b"abc", 1, 2) != b"ab":
        raise ValueError("history")
    if dry_run:
        return dict(inputs=len(args[2]))
    data = replay(args)
    hard = args[-1]
    prior = evidence("355.results", "f7dd4bd170fff287981b21d2669d3733ce2c5ad731b470e4a6940b4d7708f26e")["development"]
    _, speech, _, old, add = data[625]
    if np.flatnonzero(add & speech).tolist() != prior["ids"]:
        raise ValueError("625 speech")
    bits = np.frombuffer(data[625][0], "u1")
    gap = np.arange(330)
    changed = (gap >= 100) & (gap <= 155) & (bits >= 4) & np.isin(bits & 3, [1, 2])
    if np.flatnonzero(changed).tolist() != prior["gap_changes"]:
        raise ValueError("625 gap")
    witnesses = [(bits, j, i) for i, (bits, speech, _, _, add) in data.items()
                 for j in np.flatnonzero(speech & add).tolist()]
    targets = (255, 371, 379, 383)
    stats = []
    for length in (1, 10, 20, 50, 100, 330):
        seen = {}
        for bits, j, i in witnesses:
            seen.setdefault(history(bits, j, length), (i, j))
        hit, gained, detail = set(), [], {}
        for i, (bits, speech, post, old, add) in data.items():
            js = post[add[post]]
            collisions = [seen.get(history(bits, int(j), length)) for j in js]
            if i in targets:
                detail[i] = dict(hops=js.tolist(), witnesses=collisions)
            if old[post[:20]].any():
                hit.add(i)
            elif any(j < post[0]+20 and match is None for j, match in zip(js, collisions)):
                hit.add(i)
                gained.append(i)
        stats.append(dict(length=length, hit=len(hit), gained=gained, hard=sum(i in hit for i in hard),
                          targets=detail))
    if any(not set(a["gained"]) <= set(b["gained"]) for a, b in zip(stats, stats[1:])):
        raise ValueError("nested")
    return dict(witnesses=len(witnesses), unsafe_views=len({i for _, _, i in witnesses}),
                gap_old_only=int((changed & old).sum()), gap_new_only=int((changed & add).sum()),
                stats=stats, histories={i: r[0].hex() for i, r in data.items()})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "coherence", "clipped"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
