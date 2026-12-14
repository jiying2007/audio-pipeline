"""FE-F10-357. Keep the existing decisions and confirm extra requests causally."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_release_disagreement import fixtures
from f10_release_wave_summary import compare
from f10_release_waves import evidence, measure, passed, setups, sources, waveform


def confirm(request):
    count = 0
    result = np.zeros(len(request), dtype=bool)
    for j, flag in enumerate(request):
        count = min(10, count+1) if flag else 0
        result[j] = count == 10
    return result


def evaluate(base, probe, coherence, clipped, pin, dry_run):
    programs = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != [
            "1e723bed03cf6f0adf0a8c52bf251f59a2ab9eb647e4c1a5cdaf8e78df56694e", "9ddd24befb921a55b46cdf333d4745007129710d031aa062772b1f6920c7dedd"]:
        raise ValueError("probe identity")
    _, models, rows, inputs, original, hard = fixtures(base, coherence, clipped, "fff3337cf1117819203dcdd4846866234fe05251f0daedbe638906984297fc7b")
    histories = evidence("356.results", pin)["development"]["histories"]
    if (len(histories) != 640 or np.flatnonzero(confirm([1]*9+[0]+[1]*11)).tolist() != [19, 20]):
        raise ValueError("reset or coverage")
    setup, load = setups([]), sources()
    controls = set()
    jobs = []
    for row in rows:
        i, k = row["index"], row["background"]
        bits = np.frombuffer(bytes.fromhex(histories[str(i)]), "u1")
        if len(bits) != 330 or bits.max() > 11:
            raise ValueError("history")
        lead = 1 if i < 136 else original[i-136]["lead"]
        speech, post = models[k][0][0].labels(inputs[i]["start"], lead)
        mask, old, new = bits >= 4, (bits & 2) != 0, (bits & 1) != 0
        for name, req in (("old", old), ("new", new)):
            ref = row[name]
            if (bool(req[speech].any()) != ref["false"] or int((req & mask)[speech].sum()) != ref["error"]
                    or bool(req[post[:20]].any()) != ref["timely"]
                    or bool((req & mask)[post[:20]].any()) != ref["hit"]):
                raise ValueError("request drift")
        extra = confirm(new)
        if (not np.array_equal(extra[:159], confirm(new[:159]))
                or not np.array_equal(extra, np.lib.stride_tricks.sliding_window_view(
                    np.pad(new, (9, 0)), 10).all(axis=1))):
            raise ValueError("causality")
        request = old | extra
        active = request & mask
        changed = np.flatnonzero(active & ~old).tolist()
        test = bool(changed) or k not in controls
        if not changed:
            controls.add(k)
        jobs.append((row, request, bits, changed, test, lead, speech, post))
    if controls != {5, 13}:
        raise ValueError("controls")
    if dry_run:
        return dict(views=len(jobs), replay=sum(j[4] for j in jobs))

    def trial(job):
        row, request, bits, changed, test, lead, speech, post = job
        i, k = row["index"], row["background"]
        score = row["old"]["score"]
        if test:
            pair, key = load(i)
            if key != inputs[i]["sha256"]:
                raise ValueError("input")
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
            if not changed and score != row["old"]["score"]:
                raise ValueError("control")
        selected = request & (bits >= 4)
        candidate = dict(false=bool(request[speech].any()), timely=bool(request[post[:20]].any()),
                         error=int(selected[speech].sum()), hit=bool(selected[post[:20]].any()),
                         score=score, all_pass=all(passed(score)))
        return dict(index=i, background=k, changed=changed, replay=test, new=candidate,
                    old=row["old"], base=row["base"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(trial, jobs))
    by_id = {r["index"]: r for r in results}
    groups = {k: compare([r for r in results if r["background"] == k]) for k in (5, 13)}
    summary = compare([by_id[i] for i in hard])
    met = all(not r["new"]["false"] and r["new"]["timely"] and r["new"]["all_pass"]
              for r in results) and all(by_id[i]["new"]["hit"] for i in hard)
    return dict(met=met, groups=groups, hard=summary, rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "probe", "coherence", "clipped"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
