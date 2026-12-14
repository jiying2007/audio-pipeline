"""FE-F10-379. Previously unseen offsets at mask recovery."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_motion_timing import variants
import subprocess
from f10_previous_request import decisions
from f10_trigger_interval import interval
from f10_release_waves import evidence, measure, model, passed, render, setups, waveform


def evaluate(timer, base, probe, coherence, support, pin, dry_run):
    timers = [timer, Path(str(timer)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in timers] != ["358f6f6955a1bc6de8b2c241895a4e9bdf8d473504591c1a00da9a8e9d235908","3955b1cdbaf94cb7f0a6f1a834e30780c6943779749857c05740993d51f1b1e8"]:
        raise ValueError("timer identity")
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
    if evidence("378.results", pin)["development"]["changed"]:
        raise ValueError("baseline")
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    known = {r["sha256"] for r in evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]}
    for batch, key in [(366, "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8"), (369, "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de")]:
        known.update(r["input"] for r in evidence(f"{batch}.results", key)["development"]["rows"])
    jobs = [(i+136, r, offset) for i, r in enumerate(original)
            if r["kind"] == "mid" and r["scale"] == 1 and r["hop"] == 150
            and r["mode"] in ("lag3", "inverted")
            for n in (2, 10, 39, 79, 159, 161, 240, 321) for offset in (-n, n)]
    if len(jobs) != 128 or len(known) != 800:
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
        raw = (2*old+new).astype("u1")
        submit, candidate, left = [v[0] for v in decisions(mask[None], raw[None])]
        expected = np.column_stack((2*submit+candidate, left)).astype("u1").tobytes()
        wire = bytes([255])+(4*mask+raw).tobytes()
        for exe in timers:
            p = subprocess.run([exe], input=wire, capture_output=True, timeout=15, check=True)
            if p.stdout != expected or p.stderr:
                raise ValueError("timer")
        def actions(code):
            return interval(mask, code == 3, (code & 1) != 0, 18) | ((mask > 0) & (code >= 2))
        base_flags = actions(raw)
        if not np.array_equal(actions(submit), candidate) or np.any(candidate & ~base_flags):
            raise ValueError("subset")
        speech, post = models[k][0][0].labels(start, lead)
        row = dict(index=i, offset=offset, input=digest, case=k,
                   lost=np.flatnonzero((mask > 0) & (raw != submit)).tolist(),
                   changed=np.flatnonzero(base_flags ^ candidate).tolist())
        for name, code, flags in (("old", raw, base_flags), ("new", submit, candidate)):
            y = waveform(arms[1], quiet, cal, pair, flags)
            if not np.array_equal(y[:, 160], mask):
                raise ValueError("mask")
            if name == "old":
                reference = y
            else:
                diff = base_flags ^ candidate
                stable = ~(diff | np.r_[False, diff[:-1]])
                if reference[stable].tobytes() != y[stable].tobytes():
                    raise ValueError("outside overlap")
            score = measure(y, pair, noise, start, voice)
            row[name] = dict(score=score, ok=all(passed(score)), false=bool(code[speech].any()),
                             error=int(flags[speech].sum()), timely=bool(code[post[:20]].any()),
                             hit=bool(flags[post[:20]].any()))
        return row

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs))
    if len({r["input"] for r in rows}) != 128:
        raise ValueError("duplicate")
    met = all(not r["old"]["false"] and all(not x["false"] and not x["error"]
              and x["ok"] and x["timely"] and x["hit"] for x in (r["old"], r["new"])) for r in rows)
    return dict(met=met, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("timer", "base", "probe", "coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
