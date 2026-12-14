"""FE-F10-363. Causal extension of newly active cross-support releases."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_release_gain_coverage import fixtures
from f10_release_transfer import labels
from f10_release_wave_summary import compare
from f10_release_waves import evidence, measure, passed, setups, sources, waveform


def extend(mask, pulse):
    remaining = 0
    output = np.zeros(len(mask), dtype=bool)
    for j, active in enumerate(mask):
        if not active:
            remaining = 0
        elif pulse[j]:
            remaining = 20
        if remaining:
            output[j] = True
            remaining -= 1
    return output


def evaluate(probe, pin, dry_run):
    programs, rows, histories, original = fixtures(probe, pin)
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    hard = evidence("359.results", "77bdf8a39aa42ddb2aedbb4e532069a73c4ee518c3355242abf67a2015c2ae0a")["development"]["hard"]
    mask = np.ones(60, dtype=bool)
    pulse = np.zeros(60, dtype=bool)
    pulse[[0, 10, 35]] = True
    mask[38] = False
    if np.flatnonzero(extend(mask, pulse)).tolist() != list(range(30))+[35, 36, 37]:
        raise ValueError("timer")
    jobs, controls = [], set()
    for row in rows:
        i, k = row["index"], row["background"]
        bits = np.frombuffer(bytes.fromhex(histories[str(i)]), "u1")
        mask = bits >> 2
        old = (mask != 0) & ((bits & 2) != 0)
        pulse = np.zeros(len(bits), dtype=bool)
        pulse[row["changed"]] = True
        if np.any(pulse & ((mask == 0) | old)):
            raise ValueError("invalid union delta")
        baseline = old | pulse
        active = old | extend(mask, pulse)
        if (np.any(baseline & ~active) or np.any(active & (mask == 0))
                or not np.array_equal(active[:159], old[:159] | extend(mask[:159], pulse[:159]))):
            raise ValueError("prefix or subset")
        lead = 1 if i < 136 else original[i-136]["lead"]
        speech, post = labels(inputs[i]["start"], lead)
        ref = row["new"]
        if (int(baseline[speech].sum()) != ref["error"]
                or np.flatnonzero(baseline[post]).tolist() != ref["hits"]):
            raise ValueError("decision drift")
        extra = np.flatnonzero(active & ~baseline).tolist()
        replay = bool(extra) or k not in controls
        if not extra:
            controls.add(k)
        jobs.append((row, mask, active, lead, speech, post, extra, replay))
    if controls != {5, 13} or len(jobs) != 640:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs), replay=sum(j[-1] for j in jobs))
    setup, load = setups([]), sources()

    def trial(job):
        row, mask, active, lead, speech, post, extra, replay = job
        i, k = row["index"], row["background"]
        ref = row["new"]
        score = ref["score"]
        if replay:
            pair, key = load(i)
            if key != inputs[i]["sha256"]:
                raise ValueError("input")
            quiet, cal, _, noise, _, voices = setup[k, lead]
            if i < 136:
                voice = .5*voices[1]
            else:
                r = original[i-136]
                voice = r["scale"]*voices[("original", "mid").index(r["kind"])]
            y = waveform(programs, quiet, cal, pair, active)
            if not np.array_equal(y[:, 160], mask):
                raise ValueError("mask drift")
            score = measure(y, pair, noise, inputs[i]["start"], voice)
            score["delta"] = float(score["delta"])
            if not extra and score != ref["score"]:
                raise ValueError("unchanged")
        hits = np.flatnonzero(active[post]).tolist()
        error = int(active[speech].sum())
        hit = bool(active[post[:20]].any())
        new = dict(score=score, all_pass=all(passed(score)), error=error, hit=hit, hits=hits,
                   false=ref["false"] or bool(error), timely=ref["timely"] or hit)
        return dict(index=i, background=k, base=row["base"], old=ref, new=new, extra=extra,
                    replay=replay, speech_hops=np.flatnonzero(active & speech).tolist())

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(trial, jobs))
    lookup = {inputs[r["index"]]["sha256"]: r for r in results}
    focus = [lookup[inputs[h["index"]]["sha256"]] for h in hard]
    if len(lookup) != 640 or len(focus) != 21:
        raise ValueError("hard coverage")
    groups = {k: compare([r for r in results if r["background"] == k]) for k in controls}
    met = all(not r["new"]["false"] and r["new"]["timely"] and r["new"]["all_pass"]
              for r in results) and all(r["new"]["hit"] for r in focus)
    return dict(met=met, groups=groups, hard=compare(focus), rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
