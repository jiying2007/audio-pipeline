"""Pair 416 release actions with a guarded upstream decision on changed views."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_trigger_interval import interval
from f10_release_waves import sources
from f10_release_transfer import labels
from f10_timer_shift import evidence, measure, model, passed, setups, variants, waveform


def evaluate(pin, history, base, probe, coherence, support, dry_run):
    selected = evidence("424.results", pin)["development"]["rows"]
    changed = {(r["i"], r["off"]): r for r in selected}
    saved = evidence("416.results", history)["development"]["rows"]
    arms = [[p, Path(str(p)+"san")] for p in (base, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != [
            "1e723bed03cf6f0adf0a8c52bf251f59a2ab9eb647e4c1a5cdaf8e78df56694e",
            "9ddd24befb921a55b46cdf333d4745007129710d031aa062772b1f6920c7dedd",
            "db73abeb7a4c56925bcc0d6aa4890aa615233ffc144e79b4e5179ec57ba1d201", "62fec6a006deee972e885a728297ebc312b4020797bbe87d5028bdbef0e96381"]:
        raise ValueError("wave identity")
    models = {k: [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", k),
                  model(support, "da3eb04786af162da763d75161b5ff3da9635ce8778e48c4824bb4535416cf8d", 359, "77bdf8a39aa42ddb2aedbb4e532069a73c4ee518c3355242abf67a2015c2ae0a", k)]
              for k in (5, 13)}

    def read(n, key):
        return evidence(f"{n}.results", key)["development"]["rows"]

    inputs = read(243, "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")
    original = read(127, "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")
    shifts = {(r["index"], r["offset"]): r["input"] for r in
              read(366, "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8") +
              read(369, "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de") +
              read(379, "69e1afd877f7c10626e608a2931228f3538178e4b78bd5760f59e071fc1060ac") if r["offset"]}
    records = {(r["i"], r["off"]): r for r in saved}
    if len(records) != 928 or len(changed) != 76 or not changed.keys() <= records.keys():
        raise ValueError("coverage")
    jobs = list(changed)
    for background in (5, 13):
        jobs.append(next(key for key, r in records.items() if key not in changed and r["k"] == background))
    if dry_run:
        return dict(n=len(jobs))
    setup, load = setups([]), sources()

    def trial(key):
        i, offset = key
        k = records[key]["k"]
        r = original[i-136] if i >= 136 else None
        lead = r["lead"] if r else 1
        quiet, cal, bg, noise, _, voices = setup[k, lead]
        voice = r["scale"]*voices[("original", "mid").index(r["kind"])] if r else .5*voices[1]
        start = inputs[i]["start"]+offset
        if offset:
            pair = bg.copy()
            pair[start:start+16000] += np.column_stack((voice, dict(variants(voice))[r["mode"]]))

            hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
            digest = hashlib.sha256(b"".join(bytes([1])+h.tobytes() for h in hops)).hexdigest()
            if digest != shifts[key]:
                raise ValueError("shift")
        else:
            pair, digest = load(i)
            if digest != inputs[i]["sha256"]:
                raise ValueError("original")
        scores, shadow = [], []
        for m, w, cut in models[k]:
            x = m.features(pair)
            if not np.array_equal(x[:139], m.features(pair[:140*160])[:139]):
                raise ValueError("prefix")
            scores.append(x@w > cut)
            weights = w.copy()
            weights[8:12] = 0.
            shadow.append(x@weights > cut)
        old, b = scores
        joint = shadow[0] & shadow[1]
        extra = joint & ~np.r_[False, joint[:-1]] & ~old & ~b

        primary = old | extra
        speech, post = labels(start, lead)
        effects = []
        for programs in arms:
            bare = waveform(programs, quiet, cal, pair, np.zeros(330, bool))
            mask = bare[:, 160]
            if key in changed and measure(bare, pair, noise, start, voice) != changed[key][
                    "new" if effects else "old"]:
                raise ValueError("424 drift")
            allowed = mask > 0
            held = interval(mask, primary & b, b, 18)
            idx = np.arange(len(mask))
            last = np.maximum.accumulate(np.where(allowed & extra, idx, -1))
            reset = np.maximum.accumulate(np.where(~allowed, idx, -1))
            active = held | (primary & allowed) | ((last > reset) & (idx-last < 20))
            y = waveform(programs, quiet, cal, pair, active)
            if not np.array_equal(mask, y[:, 160]):
                raise ValueError("feedback")
            score = measure(y, pair, noise, start, voice)
            stats = [bool((primary | b)[speech].any()), bool(active[speech].any()),
                     bool((primary | b)[post[:20]].any()), bool(active[post[:20]].any()),
                     all(passed(score))]
            effects.append((mask, active, stats, score, y))
        m, a, before, old_score, y0 = effects[0]
        n, z, after, new_score, y1 = effects[1]
        if before != records[key]["new"] or old_score != records[key].get("score", old_score):
            raise ValueError("416 drift")
        if np.flatnonzero(m != n).tolist() != changed.get(key, {}).get("hops", []):
            raise ValueError("mask drift")
        diff = (m != n) | (a != z)
        stable = ~(diff | np.r_[False, diff[:-1]])
        if y0[stable].tobytes() != y1[stable].tobytes():
            raise ValueError("overlap drift")
        return dict(i=i, off=offset, before=before, after=after, old=old_score, new=new_score,
                    action_diff=np.flatnonzero(a != z).tolist(), added=int((~a & z & speech).sum()))

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs))
    updated = {k: r["new"] for k, r in records.items()}
    def summary():
        raw, error, request, timely, acoustic = np.array(list(updated.values())).T
        joint = ~raw & ~error & request & timely & acoustic
        return [int(a.sum()) for a in (raw, error, request, timely, acoustic, joint)]
    baseline = summary()
    for key, row in zip(jobs, rows):
        updated[key] = row["after"]
    old, new = [np.array([passed(r[k]) for r in rows]) for k in ("old", "new")]
    return dict(rows=rows, baseline=baseline, result=summary(), added=sum(r["added"] for r in rows),
                losses=(old & ~new).sum(axis=0).tolist(), gains=(new & ~old).sum(axis=0).tolist())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pin")
    cli.add_argument("history")
    for name in ("base", "probe", "coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
