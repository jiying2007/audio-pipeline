"""FE-F10-354. Paired waveform check of fixed dual-mic release decisions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_mask_coverage import evidence, measure, passed, render, setups, sources


def model(path, pin, batch, digest, background):
    if hashlib.sha256(path.read_bytes()).hexdigest() != pin:
        raise ValueError("feature identity")
    spec = importlib.util.spec_from_file_location("feature"+str(batch), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    data = evidence(str(batch)+".results", digest)["development"]
    fold, = [f for f in data["folds"] if f["test"] == background]
    if fold["train"] != 18-background:
        raise ValueError("fold")
    return mod, np.array(fold["weights"]), fold["cutoff"]


def waveform(programs, quiet, cal, pair, release):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    flags = np.r_[1, 1+release.astype(int)]
    if len(flags) != len(hops):
        raise ValueError("alignment")
    payload = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    payload += b"".join(bytes([int(f)])+hop.tobytes() for f, hop in zip(flags, hops))
    raw = None
    for program in programs:
        p = subprocess.run([program], input=payload, capture_output=True, timeout=30, check=True)
        if p.stderr or (raw is not None and raw != p.stdout):
            raise ValueError("sanitizer")
        raw = p.stdout
    y = np.frombuffer(raw, "=f4").reshape(len(hops), 161)[1:]
    if not np.isfinite(y).all():
        raise ValueError("nonfinite")
    return y


def evaluate(base, probe, coherence, clipped, background, shard, dry_run):
    arms = [[p, Path(str(p)+"san")] for p in (base, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != [
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252",
            "1e723bed03cf6f0adf0a8c52bf251f59a2ab9eb647e4c1a5cdaf8e78df56694e",
            "9ddd24befb921a55b46cdf333d4745007129710d031aa062772b1f6920c7dedd"]:
        raise ValueError("probe identity")
    models = [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                    319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", background),
              model(clipped, "956ef628b3ebd6a4a63f4c9ca477b0c4fa6302bd72a87836e32b95a8c2b61789",
                    328, "acc62ff7a5d97e294dbfc70479dbcfd9d3956aa5ed2bbc30fc9b8ef7c9a14605", background)]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    shift = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]["rows"]
    mix = evidence("178.results", "0eee4a369be9e47bbcb97015182d9364c398668c89f5b75f29a83ab470810eb4")["development"]["rows"]
    ids = {}
    for i, r in enumerate(inputs):
        if r["case"] == background:
            ids.setdefault(r["sha256"], i)
    if len(ids) != {5: 384, 13: 256}[background]:
        raise ValueError("coverage")
    jobs = [i for i in ids.values() if i % 4 == shard]
    if dry_run:
        return dict(count=len(jobs))
    setup, load = setups([]), sources()

    def trial(i):
        pair, key = load(i)
        start = inputs[i]["start"]
        if i < 136:
            lead, scale, kind, anchor = 1, .5, 1, shift[i]["scores"]
        else:
            r = original[i-136]
            lead, scale, kind, anchor = r["lead"], r["scale"], ("original", "mid").index(r["kind"]), mix[i-136]
        quiet, cal, _, noise, _, voices = setup[background, lead]
        voice = scale*voices[kind]
        base_y, digest = render(arms[0], quiet, cal, pair)
        if digest != key or key != inputs[i]["sha256"] or measure(base_y, pair, noise, start, voice) != anchor:
            raise ValueError("baseline "+str(i))
        if i == jobs[0] and waveform(arms[1], quiet, cal, pair, np.zeros(330)).tobytes() != base_y.tobytes():
            raise ValueError("zero control")
        mask = base_y[:, 160] != 0
        row = dict(index=i, background=background, base=anchor)
        for name, (mod, weights, cutoff) in zip(("old", "new"), models):
            speech, post = mod.labels(start, lead)
            request = mod.features(pair)@weights > cutoff
            selected = request & mask
            y = waveform(arms[1], quiet, cal, pair, request)
            affected = selected | np.r_[False, selected[:-1]]
            if (not np.array_equal(y[:, 160], base_y[:, 160])
                    or y[~affected].tobytes() != base_y[~affected].tobytes()):
                raise ValueError("mask or overlap")
            score = measure(y, pair, noise, start, voice)
            row[name] = dict(false=bool(request[speech].any()), timely=bool(request[post[:20]].any()),
                             error=int(selected[speech].sum()), hit=bool(selected[post[:20]].any()),
                             all_pass=all(passed(score)), score=score)
        return row

    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(trial, jobs))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "probe", "coherence", "clipped"):
        cli.add_argument(name, type=Path)
    cli.add_argument("background", type=int, choices=(5, 13))
    cli.add_argument("shard", type=int, choices=range(4))
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
