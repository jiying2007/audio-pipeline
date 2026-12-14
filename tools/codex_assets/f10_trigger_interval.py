"""FE-F10-371. Necessary timer interval from fixed trigger and waveform traces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_timer_shift import binaries, evidence, measure, model, passed, render, setups, stream, variants, waveform


def interval(mask, old, new, length):
    pulse = (mask != 0) & (old | new)
    def recent(flags, n):
        padded = np.pad(flags, (n-1, 0))
        return np.lib.stride_tricks.sliding_window_view(padded, n).any(axis=1)
    return (mask != 0) & (recent(pulse & ~old, 20) | recent(pulse & old, length))


def evaluate(timer, base, probe, coherence, support, pin, dry_run):
    timers = binaries(timer)
    arms = [[p, Path(str(p)+"san")] for p in (base, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != [
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252",
            "1e723bed03cf6f0adf0a8c52bf251f59a2ab9eb647e4c1a5cdaf8e78df56694e", "9ddd24befb921a55b46cdf333d4745007129710d031aa062772b1f6920c7dedd"]:
        raise ValueError("wave identity")
    models = {k: [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", k),
                  model(support, "da3eb04786af162da763d75161b5ff3da9635ce8778e48c4824bb4535416cf8d", 359, "77bdf8a39aa42ddb2aedbb4e532069a73c4ee518c3355242abf67a2015c2ae0a", k)]
              for k in (5, 13)}
    shifted = evidence("369.results", "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de")["development"]["rows"]
    frozen = evidence("370.results", pin)["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    jobs = {(r["index"], r["offset"]): r for r in shifted}
    for r in frozen:
        if r["new"]["error"]:
            jobs.setdefault((r["index"], 0), None)
    if len(frozen) != 640 or len(shifted) != 104 or len(jobs) != 110:
        raise ValueError("coverage")
    if dry_run:
        return dict(replay=len(jobs))
    setup = setups([])
    anchor = {r["index"]: r for r in frozen}

    def trial(item):
        (i, offset), record = item
        r = original[i-136]
        k = r["case"]
        quiet, cal, bg, noise, _, voices = setup[k, r["lead"]]
        voice = r["scale"]*voices[("original", "mid").index(r["kind"])]
        start = 160*r["hop"]+offset
        pair = bg.copy()
        pair[start:start+16000] += np.column_stack((voice, dict(variants(voice))[r["mode"]]))
        frames, digest = render(arms[0], quiet, cal, pair)
        if digest != (record["input"] if record else r["sha256"]):
            raise ValueError("input")
        mask = frames[:, 160].astype("u1")
        old, new = [m.features(pair)@w > cut for m, w, cut in models[k]]
        speech, post = models[k][0][0].labels(start, r["lead"])
        lo, first = stream(timers, mask[None], old[None], new[None])
        hi, last = stream(timers, mask[None], np.zeros_like(old)[None], (old | new)[None])
        if record and (first != record["timer"] or last != record["candidate"]["timer"]):
            raise ValueError("timer identity")
        lo, hi = lo[0], hi[0]
        if (lo[speech].any() or (record and int(hi[speech].sum()) != record["candidate"]["error"])
                or (not offset and np.flatnonzero(hi & speech).tolist() != anchor[i]["speech_hops"])):
            raise ValueError("error drift")
        failures = []
        for t in np.flatnonzero(hi & speech).tolist():
            j = int(np.flatnonzero((mask[:t+1] != 0) & old[:t+1])[-1])
            if not 0 < t-j < 20:
                raise ValueError("trigger")
            failures.append(dict(hop=t, source=j, age=t-j, both=bool(new[j]),
                                 mask=mask[j:t+1].tolist()))
        scores = []
        previous = lo
        target = i in (220, 348) and offset == -60
        for length in range(1, 21):
            active = interval(mask, old, new, length)
            if (np.any(previous & ~active) or np.any(active & ~hi)
                    or (length == 1 and not np.array_equal(active, lo))
                    or (length == 20 and not np.array_equal(active, hi))
                    or int(active[speech].sum()) != sum(f["age"] < length for f in failures)):
                raise ValueError("interval")
            previous = active
            if target or (failures and length in (1, 20)):
                y = waveform(arms[1], quiet, cal, pair, active)
                result = measure(y, pair, noise, start, voice)
                if not np.array_equal(mask, y[:, 160]):
                    raise ValueError("mask")
                if length in (1, 20):
                    ref = (record["new" if length == 1 else "candidate"] if record else
                           anchor[i]["old" if length == 1 else "new"])
                    if result != ref["score"]:
                        raise ValueError("wave drift")
                scores.append(dict(length=length, end=result["end"][0], passed=all(passed(result))))
        return dict(index=i, offset=offset, failures=failures, target=target, scores=scores)

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs.items()))
    safe = min(f["age"] for r in rows for f in r["failures"])
    targets = [r for r in rows if r["target"]]
    if len(targets) != 2 or sum(bool(r["failures"]) for r in rows) != 26:
        raise ValueError("witness count")
    good = [j+1 for j in range(20) if all(r["scores"][j]["passed"] for r in targets)]
    return dict(safe_max=safe, good=good, feasible=[n for n in good if n <= safe], rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("timer", "base", "probe", "coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
