"""Frozen 430 plus the 431 short pulse. Compare waves and timing by cohort."""
import subprocess
import zlib
from f10_offset_history import rows
from f10_short_offset import delayed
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



def evaluate(pin, history, timer, probe, coherence, support, dry_run):
    prior = evidence("430.results", history)["development"]
    previous = {(r["i"], r["off"]): r for r in prior["rows"]}
    long = evidence("427.results", "987f0a9515b582aa1f09a28f65b2edb09febda21d0d0c86627ae21d3719d3faf")["development"]["selected"]
    spec = evidence("431.results", pin)["development"]["selected"]
    if spec["lag"] != 5 or long["lag"] != 80:
        raise ValueError("lag")
    weights = np.array(spec["weights"])
    header = np.r_[weights, spec["threshold"]].astype("=f8").tobytes()
    timers, programs = [[p, Path(str(p)+"san")] for p in (timer, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in timers+programs] != ["6294d69f931152db52c816e3456f324471896ab62ae631051ed391bff3f73203","67bfab50f06e92dc87614142723db2478dec5b53e2ab562c68c56cb922fc8401","db73abeb7a4c56925bcc0d6aa4890aa615233ffc144e79b4e5179ec57ba1d201","62fec6a006deee972e885a728297ebc312b4020797bbe87d5028bdbef0e96381"]:
        raise ValueError("identity")
    for exe in timers:
        for data, status in [(b"\x02", 5), (b"\x01", 5), (b"\x01"+np.full(16, np.nan).tobytes(), 6)]:
            bad = subprocess.run([exe], input=header+data, capture_output=True, timeout=30)
            if bad.returncode != status or bad.stdout or bad.stderr:
                raise ValueError("invalid input")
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

    def indexed(n, digest):
        return {(r["i"], r["off"]): r for r in rows(n, digest)}
    records = indexed(416, "e4d228f47260d916a6936f279cd7208dbd563940069781cf518beaa75d9a6c80")
    guards = indexed(424, "5ca9eb4ae9894e157370fcf8eca7e3e2db83d595f7d3e2ee8d3d3cda8f1eb503")
    saved = indexed(425, "c67077b9891416bb39e9d3d7d6e0ff348d757ab2f91bc08233cb1896ef9da38b")
    traces = {(r["i"], r["offset"]): r for r in rows(374, "498b891930c22939a0d194aa9ae74490ed4b908303d4403fd8c3a5efafa15fd1")}
    if len(records) != 928 or len(traces) != 800 or any(r["action_diff"] for r in saved.values()):
        raise ValueError("coverage")
    if dry_run:
        return dict(n=len(records))
    setup, load = setups([]), sources()

    def encode(features):
        return b"\x00"+b"".join(b"\x01"+v.tobytes() for v in features.astype("=f8"))

    def trial(key, control=False):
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
            if not scores:
                features = x
            scores.append(x@w > cut)
            reduced = w.copy()
            reduced[8:12] = 0.
            shadow.append(x@reduced > cut)
        old, b = scores
        joint = shadow[0] & shadow[1]
        extra = joint & ~np.r_[False, joint[:-1]] & ~old & ~b

        primary = old | extra
        speech, post = labels(start, lead)

        if key in traces:
            bits = np.frombuffer(zlib.decompress(bytes.fromhex(traces[key]["trace"])), "u1")
            mask = (bits >> 2) > 0
            if key in guards:
                mask[guards[key]["hops"]] = True
        else:
            mask = waveform(programs, quiet, cal, pair, np.zeros(330, bool))[:, 160] > 0
        idx = np.arange(len(mask))
        last = np.maximum.accumulate(np.where(mask & extra, idx, -1))
        reset = np.maximum.accumulate(np.where(~mask, idx, -1))
        active = (interval(mask, primary & b, b, 18) | (primary & mask)
                  | ((last > reset) & (idx-last < 20)))
        original_hit = delayed(features, long)
        raw = primary | b | original_hit
        active |= mask & original_hit
        hit = delayed(features, spec)
        wire = encode(features)
        after = active | (mask & hit)
        diff = after ^ active
        def status(request, action):
            return [bool(request[speech].any()), bool(action[speech].any()),
                    bool(request[post[:20]].any()), bool(action[post[:20]].any())]
        before = previous[key]["after"] if key in previous else records[key]["new"]
        if status(raw, active) != before[:4]:
            raise ValueError("timing")
        flags = status(raw | hit, after)
        result = dict(i=i, off=offset, k=k, before=before, after=flags+[before[4]],
                      changed=int(diff.sum()), speech=int(hit[speech].sum()),
                      added=int(diff[speech].sum()), post=int(diff[post].sum()))
        if diff.any() or control:
            out = [waveform(programs, quiet, cal, pair, a) for a in (active, after)]
            stable = ~(diff | np.r_[False, diff[:-1]])
            if (any(not np.array_equal(mask, y[:, 160] > 0) for y in out)
                    or out[0][stable].tobytes() != out[1][stable].tobytes()):
                raise ValueError("wave drift")
            first, second = [measure(y, pair, noise, start, voice) for y in out]
            expected = previous.get(key, {}).get("new", saved.get(key, {}).get("new"))
            if all(passed(first)) != before[4] or (expected is not None and first != expected):
                raise ValueError("score drift")
            result.update(old=first, new=second, after=flags+[all(passed(second))])
        result["timely"] = bool(hit[post[:20]].any())
        return result, wire, original_hit.tobytes(), hit.tobytes()

    with ThreadPoolExecutor(max_workers=4) as pool:
        output, wires, original_pulses, hits = zip(*pool.map(trial, records))
    for k in (5, 13):
        r = next(r for r in output if r["k"] == k and not r["changed"])
        repeated, _, _, _ = trial((r["i"], r["off"]), True)
        if repeated["old"] != repeated["new"]:
            raise ValueError("control")
    stream = header+b"".join(wires)
    for exe in timers:
        p = subprocess.run([exe], input=stream, capture_output=True, timeout=30, check=True)
        if p.stderr or p.stdout != b"".join(hits):
            raise ValueError("C pulse drift")
    if hashlib.sha256(b"".join(original_pulses)).hexdigest() != prior["digest"]:
        raise ValueError("long detector drift")
    by_key = dict(zip(records, hits))
    original_hits = b"".join(by_key[key] for key in traces if not key[1])

    def crop(job):
        i, length = job
        src = original[i-136]
        k, lead = src["case"], src["lead"]
        quiet, cal, bg = setup[k, lead][:3]
        pair, key = load(i)
        if key != inputs[i]["sha256"]:
            raise ValueError("crop source")
        start = inputs[i]["start"]
        end = start+160*length
        pair[end:] = bg[end:]
        features = models[k][0][0].features(pair)
        hit = delayed(features, spec)
        baseline = delayed(features, long)
        combined = baseline | hit
        j = np.arange(len(hit))
        speech = (((j+2)*160 > start) & (j*160 < end)) | ((j < 100) & bool(lead))
        first = (end+159)//160
        early = (j >= first) & (j < first+20)
        allowed = np.zeros_like(hit)
        if (combined & (early | speech)).any():
            allowed = waveform(programs, quiet, cal, pair, np.zeros_like(hit))[:, 160] > 0
        stats = []
        for arm in (baseline, combined):
            stats.extend([bool(arm[early].any()), bool((arm & allowed & early).any()),
                          int(arm[speech].sum()), int((arm & allowed & speech).sum())])
        return stats, encode(features), hit.tobytes()

    duration = {}
    for length in (50, 80, 95):
        with ThreadPoolExecutor(max_workers=4) as pool:
            stats, data, cropped_hits = zip(*pool.map(crop, [(i, length) for i in range(136, 648)]))
        for exe in timers:
            p = subprocess.run([exe], input=header+b"".join(data), capture_output=True,
                               timeout=30, check=True)
            if p.stderr or p.stdout != b"".join(cropped_hits):
                raise ValueError("C duration mismatch")
        duration[length] = np.array(stats).sum(axis=0).tolist()
        if duration[length][:4] != prior["duration"][str(length)]:
            raise ValueError("duration drift")
        if length == 50 and (hashlib.sha256(original_hits+b"".join(cropped_hits)).hexdigest()
                             != spec["digest"]):
            raise ValueError("selection drift")

    def totals(part):
        def stats(field):
            a = np.array([r[field] for r in part])
            joint = ~a[:, 0] & ~a[:, 1] & a[:, 2] & a[:, 3] & a[:, 4]
            return np.column_stack((a, joint)).sum(axis=0).tolist()
        changed = [r for r in part if r["changed"]]
        losses = np.zeros(5, int)
        for r in changed:
            losses += np.array(passed(r["old"])) & ~np.array(passed(r["new"]))
        return dict(n=len(part), before=stats("before"), after=stats("after"), losses=losses.tolist(),
                    changed=len(changed), speech=sum(r["speech"] for r in part),
                    added=sum(r["added"] for r in part), post=sum(r["post"] for r in part))
    groups = [totals([r for key, r in zip(records, output) if
                      (0 if not key[1] else 1 if key in traces else 2) == group]) for group in range(3)]
    if (groups[0]["after"][2]-groups[0]["before"][2] != spec["original"]
            or duration[50][4]-duration[50][0] != spec["half"]
            or any(a["before"] != b["after"] for a, b in zip(groups, prior["groups"]))):
        raise ValueError("baseline or selection drift")
    return dict(groups=groups, duration=duration, digest=hashlib.sha256(b"".join(hits)).hexdigest(),
                rows=[r for r in output if r["changed"] or r["speech"] or r["before"] != r["after"]])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pin")
    cli.add_argument("history")
    for name in ("timer", "probe", "coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
