"""FE-F10-373. Require simultaneous requests to extend original releases."""
import subprocess
from f10_trigger_interval import interval
from f10_release_gain_coverage import fixtures
from f10_release_waves import sources
from f10_release_transfer import labels
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_timer_shift import evidence, measure, model, passed, render, setups, variants, waveform



def check(programs, jobs):
    wire, expected = bytearray(), bytearray()
    for mask, old, support, active in jobs:
        wire.append(255)
        wire.extend((4*mask+2*old+support).astype("u1").tobytes())
        remaining = np.zeros(len(mask), dtype="u1")
        for flags, n in ((old, 18), (support & ~old, 20)):
            for j in np.flatnonzero(flags & (mask != 0)):
                part = remaining[j:j+n]
                np.maximum(part, np.arange(n-1, n-1-len(part), -1, dtype="u1"), out=part)
        expected.extend(np.column_stack((active, remaining)).astype("u1").tobytes())
    for exe in programs:
        result = subprocess.run([exe], input=wire, capture_output=True, check=True, timeout=15)
        if result.stdout != expected or result.stderr:
            raise ValueError("timer mismatch")
    return hashlib.sha256(expected).hexdigest()


def evaluate(timer, base, probe, coherence, support, pin, dry_run):
    timers = [timer, Path(str(timer)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in timers] != ["5b1b54911748004ef9ab1de7ac8af11d0f981285a1d483329f49c8cf403eab13","cf45bd3202eef5c4a2c686e0eaf1332411cab4b62f3d0e97913d84bab0b15640"]:
        raise ValueError("timer identity")
    for exe in timers:
        bad = subprocess.run([exe], input=b"\x0c", capture_output=True, timeout=15)
        if bad.returncode != 5 or bad.stdout or bad.stderr:
            raise ValueError("invalid code")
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
    previous = evidence("372.results", pin)["development"]["rows"]
    delta = {r["index"]: r["changed"] for r in evidence("360.results", "37f80fee51539213ccd7750d2af7cf0b7e3bd1deb2ab5beb04619bbd93b49e68")["development"]["rows"]}
    _, pulses, histories, original = fixtures(probe, "cb7fb70b5d517747bc935b114ee34d587b37a431204fcbf00ae8cf2bb4f2d7b5")
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    prior = evidence("364.results", "87607c8d1647c0f0271101d43df75a6633d9a8a5061fb3da25facc1124998a28")["development"]["rows"]
    shifted = [r for batch, key in [(366, "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8"), (369, "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de")]
               for r in evidence(f"{batch}.results", key)["development"]["rows"] if r["offset"]]
    if len(prior) != 640 or len(shifted) != 160 or len(pulses) != 640:
        raise ValueError("coverage")
    pulses = {r["index"]: r for r in pulses}
    if len(pulses) != 640 or set(pulses) != {r["index"] for r in prior}:
        raise ValueError("index coverage")
    if dry_run:
        return dict(original=len(prior), shifted=len(shifted))
    setup, load = setups([]), sources()
    controls = {next(r["index"] for r in prior if r["background"] == k) for k in (5, 13)}

    def trial(row):
        i, offset = row["index"], row.get("offset", 0)
        k = row["case"] if offset else row["background"]
        r = original[i-136] if i >= 136 else None
        lead = r["lead"] if r else 1
        quiet, cal, bg, noise, _, voices = setup[k, lead]
        voice = r["scale"]*voices[("original", "mid").index(r["kind"])] if r else .5*voices[1]
        start = inputs[i]["start"]+offset
        if offset:
            pair = bg.copy()
            pair[start:start+16000] += np.column_stack((voice, dict(variants(voice))[r["mode"]]))
            frames, digest = render(arms[0], quiet, cal, pair)
            if digest != row["input"]:
                raise ValueError("shift identity")
            mask = frames[:, 160].astype("u1")
            old, support = [m.features(pair)@w > cut for m, w, cut in models[k]]
        else:
            digest = inputs[i]["sha256"]
            bits = np.frombuffer(bytes.fromhex(histories[str(i)]), "u1")
            mask, old = bits >> 2, (bits & 2) != 0
            support = old.copy()
            support[delta[i]] ^= True
            if np.flatnonzero((mask != 0) & support & ~old).tolist() != pulses[i]["changed"]:
                raise ValueError("support mismatch")
        baseline = interval(mask, old, support, 1)
        joint = old & support
        held = interval(mask, joint, support, 18)
        active = held | ((mask != 0) & old)
        if np.any(active & ~interval(mask, old, support, 18)):
            raise ValueError("outside prior")
        speech, post = labels(start, lead)
        ref = row["new"]
        if (np.any(baseline & ~active) or np.flatnonzero(baseline[post]).tolist() != ref["hits"]
                or int(baseline[speech].sum()) != ref["error"]
                or np.flatnonzero(baseline & ~(old | support)).tolist() != row["extra"]):
            raise ValueError("baseline")
        extra = np.flatnonzero(active & ~baseline).tolist()
        replay = bool(offset or extra or i in controls)
        score = ref["score"]
        if replay:
            if not offset:
                pair, key = load(i)
                if key != digest:
                    raise ValueError("input")
            y = waveform(arms[1], quiet, cal, pair, active)
            score = measure(y, pair, noise, start, voice)
            if not np.array_equal(y[:, 160], mask) or (not extra and score != ref["score"]):
                raise ValueError("wave")
        error = int(active[speech].sum())
        hit = bool(active[post[:20]].any())
        result = dict(index=i, offset=offset, extra=extra, replay=replay,
                      was=ref["all_pass"], ok=all(passed(score)), error=error, hit=hit,
                      false=ref["false"] or bool(error), timely=ref["timely"] or hit)
        if extra:
            result["score"] = score
        return result, (mask, joint, support, held), digest

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows, traces, digests = zip(*pool.map(trial, prior+shifted))
    if len(set(digests)) != 800:
        raise ValueError("duplicate")
    if len(previous) != len(rows):
        raise ValueError("coverage drift")
    for a, b in zip(previous, rows):
        if (a["index"], a["offset"]) != (b["index"], b["offset"]) or (
                a["extra"] == b["extra"] and a != b):
            raise ValueError("replay drift")
    signature = check(timers, traces)
    met = all(r["ok"] and not r["false"] and r["timely"] and r["hit"] for r in rows)
    return dict(met=met, signature=signature, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("timer", "base", "probe", "coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
