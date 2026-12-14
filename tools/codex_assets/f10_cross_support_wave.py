"""FE-F10-360. Paired waveform replay for frozen cross-spectrum support."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_release_wave_summary import compare
from f10_release_waves import evidence, measure, model, passed, setups, sources, waveform


def evaluate(probe, feature, pin, dry_run):
    programs = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != [
            "1e723bed03cf6f0adf0a8c52bf251f59a2ab9eb647e4c1a5cdaf8e78df56694e", "9ddd24befb921a55b46cdf333d4745007129710d031aa062772b1f6920c7dedd"]:
        raise ValueError("probe identity")
    models = {k: model(feature, "da3eb04786af162da763d75161b5ff3da9635ce8778e48c4824bb4535416cf8d", 359, pin, k)
              for k in (5, 13)}
    prior = evidence("359.results", pin)["development"]
    histories = evidence("356.results", "a156743281cecce6c72ef67dee9c02ee93c0d698e94cd78ab19bbc75d742635c")["development"]["histories"]
    rows = evidence("354.results", "fff3337cf1117819203dcdd4846866234fe05251f0daedbe638906984297fc7b")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    if len(histories) != 640 or len(rows) != 640:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(rows))
    setup, load = setups([]), sources()

    def decide(row):
        i, k = row["index"], row["background"]
        bits = np.frombuffer(bytes.fromhex(histories[str(i)]), "u1")
        pair, key = load(i)
        if key != inputs[i]["sha256"] or inputs[i]["case"] != k:
            raise ValueError("input drift")
        mod, weights, threshold = models[k]
        lead = 1 if i < 136 else original[i-136]["lead"]
        speech, post = mod.labels(inputs[i]["start"], lead)
        x = mod.features(pair)
        if not np.array_equal(x[:159], mod.features(pair[:160*160])[:159]):
            raise ValueError("future leakage")
        request = x@weights > threshold
        selected = request & (bits >= 4)
        old = (bits >= 4) & ((bits & 2) != 0)
        change = np.flatnonzero(selected != old).tolist()
        hits = np.flatnonzero(selected[post]).tolist()
        stats = dict(false=bool(request[speech].any()), timely=bool(request[post[:20]].any()),
                     error=int(selected[speech].sum()), hit=bool(selected[post[:20]].any()), hits=hits)
        return row, request, lead, bits, change, stats

    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = list(pool.map(decide, rows))
    controls = {next(row["index"] for row, _, _, _, change, _ in jobs
                     if row["background"] == k and not change) for k in models}

    def trial(job):
        row, request, lead, bits, change, stats = job
        i, k = row["index"], row["background"]
        score = row["old"]["score"]
        test = bool(change) or i in controls
        if test:
            pair, key = load(i)
            if key != inputs[i]["sha256"]:
                raise ValueError("replay input")
            quiet, cal, _, noise, _, voices = setup[k, lead]
            if i < 136:
                voice = .5*voices[1]
            else:
                r = original[i-136]
                voice = r["scale"]*voices[("original", "mid").index(r["kind"])]
            y = waveform(programs, quiet, cal, pair, request)
            if not np.array_equal(y[:, 160], bits >> 2):
                raise ValueError("mask drift")
            score = measure(y, pair, noise, inputs[i]["start"], voice)
            score["delta"] = float(score["delta"])
            if not change and score != row["old"]["score"]:
                raise ValueError("control")
        stats.update(score=score, all_pass=all(passed(score)))
        return dict(index=i, background=k, changed=change, replay=test, new=stats,
                    old=row["old"], base=row["base"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(trial, jobs))
    lookup = {inputs[r["index"]]["sha256"]: r for r in results}
    hard = [lookup[inputs[h["index"]]["sha256"]] for h in prior["hard"]]
    if len(lookup) != 640 or len(hard) != 21 or any(
            (r["new"]["error"], r["new"]["hits"]) != (h["errors"], h["hits"])
            for r, h in zip(hard, prior["hard"])):
        raise ValueError("hard decisions")
    groups = {k: compare([r for r in results if r["background"] == k]) for k in models}
    for fold in prior["folds"]:
        s = groups[fold["test"]]["new"]
        if (s["false"], s["n"]-s["requested"]) != (fold["false_views"], fold["misses"]):
            raise ValueError("request drift")
    met = all(not r["new"]["false"] and r["new"]["timely"] and r["new"]["all_pass"]
              for r in results) and all(r["new"]["hit"] for r in hard)
    return dict(met=met, groups=groups, hard=compare(hard), rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("feature", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
