"""FE-F10-366. Fixed-model onset shifts with the streaming C timer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_motion_timing import variants
from f10_timer_stream import binaries, stream
from f10_release_waves import evidence, measure, model, passed, render, setups, waveform


def evaluate(timer, base, probe, coherence, support, pin, dry_run):
    timers = binaries(timer)
    arms = [[p, Path(str(p)+"san")] for p in (base, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != [
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252",
            "1e723bed03cf6f0adf0a8c52bf251f59a2ab9eb647e4c1a5cdaf8e78df56694e",
            "9ddd24befb921a55b46cdf333d4745007129710d031aa062772b1f6920c7dedd"]:
        raise ValueError("wave identity")
    models = {k: [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", k),
                  model(support, "da3eb04786af162da763d75161b5ff3da9635ce8778e48c4824bb4535416cf8d",
                        359, "77bdf8a39aa42ddb2aedbb4e532069a73c4ee518c3355242abf67a2015c2ae0a", k)] for k in (5, 13)}
    frozen = evidence("364.results", pin)["development"]["rows"]
    anchors = {r["index"]: r for r in frozen}
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    known = {r["sha256"] for r in evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]}
    jobs = [(i+136, r, offset) for i, r in enumerate(original)
            if r["kind"] == "mid" and r["scale"] == 1 and r["hop"] == 150
            and r["mode"] in ("lag3", "inverted")
            for offset in (0, -320, -160, -80, -1, 1, 80, 160, 320)]
    if len(jobs) != 72 or len(known) != 640:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs))
    setup = setups([])

    def trial(job):
        i, r, offset = job
        k, lead = r["case"], r["lead"]
        quiet, cal, bg, noise, _, voices = setup[k, lead]
        voice = voices[1]
        start = r["hop"]*160+offset
        pair = bg.copy()
        pair[start:start+16000] += np.column_stack((voice, dict(variants(voice))[r["mode"]]))
        frames, digest = render(arms[0], quiet, cal, pair)
        if (not offset and digest != r["sha256"]) or bool(offset) == (digest in known):
            raise ValueError("role drift")
        mask = frames[:, 160].astype("u1")
        requests = []
        for mod, weights, cutoff in models[k]:
            x = mod.features(pair)
            if not np.array_equal(x[:139], mod.features(pair[:140*160])[:139]):
                raise ValueError("future input")
            requests.append(x@weights > cutoff)
        old, new = requests
        active, signature = stream(timers, mask[None], old[None], new[None])
        union = (old | new) & (mask != 0)
        extended = active[0]
        extra = np.flatnonzero(extended & ~union).tolist()
        if np.any(union & ~extended) or (not offset and extra != anchors[i]["extra"]):
            raise ValueError("timer drift")
        speech, post = models[k][0][0].labels(start, lead)
        row = dict(index=i, offset=offset, case=k, input=digest, timer=signature, extra=extra)
        for name, flags in (("old", union), ("new", extended)):
            y = waveform(arms[1], quiet, cal, pair, flags)
            if not np.array_equal(y[:, 160], mask):
                raise ValueError("mask")
            if name == "old":
                ref = y
            else:
                affected = extended & ~union
                changed = affected | np.r_[False, affected[:-1]]
                if y[~changed].tobytes() != ref[~changed].tobytes():
                    raise ValueError("outside synthesis")
            score = measure(y, pair, noise, start, voice)
            score["delta"] = float(score["delta"])
            hits = np.flatnonzero(flags[post]).tolist()
            stats = dict(score=score, hits=hits, hit=bool(hits and hits[0] < 20),
                         error=int(flags[speech].sum()), all_pass=all(passed(score)),
                         false=bool((old | new | flags)[speech].any()),
                         timely=bool((old | new | flags)[post[:20]].any()))
            if not offset and stats != anchors[i][name]:
                raise ValueError("score drift")
            row[name] = stats
        return row

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs))
    if len({r["input"] for r in rows}) != 72:
        raise ValueError("duplicate")
    met = all(r["new"]["all_pass"] and not r["new"]["false"] and r["new"]["timely"] for r in rows)
    return dict(met=met, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("timer", "base", "probe", "coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
