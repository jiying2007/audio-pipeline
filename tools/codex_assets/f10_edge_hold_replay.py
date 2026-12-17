"""Replay a supplemental timer with immediate mask reset."""
import zlib
from f10_joint_timer import check
import subprocess
from time import monotonic
from f10_trigger_interval import interval
from f10_release_waves import sources
from f10_release_transfer import labels
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_timer_shift import evidence, measure, model, passed, render, setups, variants, waveform



def evaluate(edge, timer, base, probe, coherence, support, pin, dry_run):
    edges = [edge, Path(str(edge)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in edges] != [
            "660744b83d2ebbc2c8315db61e13689049a775385e2fce800bf34b3da6a5e229",
            "e922d5054caa5cedcca43a85c0aae55c8b510bf4d242cfa33ffbb227cad7eaf7"]:
        raise ValueError("edge identity")
    timers = [timer, Path(str(timer)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in timers] != ["5b1b54911748004ef9ab1de7ac8af11d0f981285a1d483329f49c8cf403eab13","cf45bd3202eef5c4a2c686e0eaf1332411cab4b62f3d0e97913d84bab0b15640"]:
        raise ValueError("timer identity")
    for exe in timers+edges:
        bad = subprocess.run([exe], input=b"\x20" if exe in edges else b"\x0c", capture_output=True, timeout=15)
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
    candidate = evidence("415.results", pin)["development"]["selected"]
    history = evidence("414.results", "fe941d9f2da3ebbd10882e9201fc6c9b2d61e4ad0be8036b1ca63f2fa8a90664")["development"]["rows"]
    saved414 = {(r["i"], r["off"]): r for r in history}
    if len(saved414) != 928 or candidate["length"] != 20:
        raise ValueError("arm")
    def records(batch, key):
        return evidence(str(batch)+".results", key)["development"]["rows"]
    inputs = records(243, "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")
    original = records(127, "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")
    first = records(374, "498b891930c22939a0d194aa9ae74490ed4b908303d4403fd8c3a5efafa15fd1")
    prior = records(373, "c973aaf1ce1a8d164a22c30e4b155f7b00872440d8c5cd546f25d8724c13c0d9")
    anchors = {(r["index"], r.get("offset", 0)): r for r in
               records(364, "87607c8d1647c0f0271101d43df75a6633d9a8a5061fb3da25facc1124998a28")+
               [s for s in records(366, "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8")+
                records(369, "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de") if s["offset"]]}
    jobs = []
    for row, ref in zip(first, prior):
        key = row["i"], row["offset"]
        if key != (ref["index"], ref["offset"]):
            raise ValueError("index")
        saved = anchors[key]
        jobs.append((saved, row["trace"], ref.get("score", saved["new"]["score"])))
    jobs.extend((r, None, r["old"]["score"]) for r in records(379, "69e1afd877f7c10626e608a2931228f3538178e4b78bd5760f59e071fc1060ac"))
    if len(first) != 800 or len(prior) != 800 or len(jobs) != 928:
        raise ValueError("coverage")
    if dry_run:
        return dict(count=len(jobs))
    setup, load = setups([]), sources()

    def trial(job, control=False):
        started = monotonic()
        row, trace, ref = job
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
            if trace is None:
                frames, digest = render(arms[0], quiet, cal, pair)
                mask = frames[:, 160].astype("u1")
            else:
                hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
                digest = hashlib.sha256(b"".join(bytes([1])+h.tobytes() for h in hops)).hexdigest()
            if digest != row["input"]:
                raise ValueError("offset")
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
        changed = old | extra
        flags = old.astype("u1") + 2*b + 4*shadow[0] + 8*shadow[1]
        if trace is not None:
            bits = np.frombuffer(zlib.decompress(bytes.fromhex(trace)), "u1")
            if not np.array_equal(bits%4, 2*old+b):
                raise ValueError("requests")
            mask = bits >> 2
        speech, post = labels(start, lead)
        def arm(a):
            held = interval(mask, a & b, b, 18)
            active = held | (a & (mask > 0))
            stats = [bool((a | b)[speech].any()), bool(active[speech].any()),
                     bool((a | b)[post[:20]].any()), bool(active[post[:20]].any())]
            return active, stats, (mask, a & b, b, held)
        original_action, _, t = arm(old)
        before, u, q = arm(changed)
        anchor = saved414[i, offset]
        ref = anchor.get("score", ref)
        if (anchor["new"] != u+[all(passed(ref))] or
                anchor["changed"] != np.flatnonzero(before ^ original_action).tolist()):
            raise ValueError("414 mismatch")
        allowed = mask > 0
        idx = np.arange(len(mask))
        last = np.maximum.accumulate(np.where(allowed & extra, idx, -1))
        reset = np.maximum.accumulate(np.where(~allowed, idx, -1))
        supplement = (last > reset) & (idx-last < 20)
        edge_data = ((flags + 16*allowed).astype("u1").tobytes(),
                     (extra + 2*supplement).astype("u1").tobytes())
        after = before | supplement
        v = [u[0], bool(after[speech].any()), u[2], bool(after[post[:20]].any())]
        diff = before ^ after
        replay = bool(diff.any() or control)
        score = ref
        if replay:
            for flags in (before, after):
                y = waveform(arms[1], quiet, cal, pair, flags)
                if not np.array_equal(mask, y[:, 160]):
                    raise ValueError("mask")
                score = measure(y, pair, noise, start, voice)
                if flags is before:
                    if score != ref:
                        raise ValueError("baseline score")
                    ref_y = y
                else:
                    stable = ~(diff | np.r_[False, diff[:-1]])
                    if ref_y[stable].tobytes() != y[stable].tobytes():
                        raise ValueError("overlap")
        result = dict(i=i, off=offset, k=k, old=u+[all(passed(ref))], new=v+[all(passed(score))],
                      added=bool((diff & speech).any()),
                      focus=bool(anchor["new"][3] and not anchor["old"][3]),
                      post=int(diff[post].sum()),
                      changed=np.flatnonzero(diff).tolist(), replay=replay)
        if diff.any():
            result["score"] = score
            result["prior"] = ref
        # Shared waveform helpers have longer defaults. Reject any job whose
        # entire elapsed time exceeds this experiment's per-process allowance.
        if monotonic() - started > 15:
            raise TimeoutError("waveform job exceeds 15 s")
        return result, t, q, digest, edge_data

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows, left, right, ids, edge_jobs = zip(*pool.map(trial, jobs))
    for background in (5, 13):
        index = next((j for j, r in enumerate(rows)
                      if r["k"] == background and not r["changed"]), None)
        if index is None:
            raise ValueError(("no unchanged input", background))
        tested, _, _, identity, raw = trial(jobs[index], control=True)
        if (tested != dict(rows[index], replay=True) or identity != ids[index]
                or raw != edge_jobs[index]):
            raise ValueError("control drift")
        rows[index]["replay"] = True
    wire = b"".join(b"\xff"+flags for flags, _ in edge_jobs)
    expected = b"".join(pulse for _, pulse in edge_jobs)
    for p in edges:
        probe = subprocess.run([p], input=wire, capture_output=True, timeout=15, check=True)
        if probe.stderr or probe.stdout != expected:
            raise ValueError("edge mismatch")
    if {r["k"] for r in rows if r["replay"] and not r["changed"]} != {5, 13}:
        raise ValueError("missing unchanged control")
    if len(set(ids)) != len(rows):
        raise ValueError("duplicates")
    def group(part):
        old = np.array([r["old"] for r in part])
        new = np.array([r["new"] for r in part])
        return dict(old=old.sum(axis=0).tolist(), new=new.sum(axis=0).tolist(),
                    lost=(old & ~new).sum(axis=0).tolist(), added=sum(r["added"] for r in part),
                    changed=sum(bool(r["changed"]) for r in part), replay=sum(r["replay"] for r in part))
    known = group(rows[:800])
    if (known["new"][1] != candidate["speech"] or known["new"][3] != candidate["timely"]
            or known["changed"] != candidate["changed"]
            or sum(r["post"] for r in rows[:800] if r["focus"]) != candidate["post"]
            or sum(len(r["changed"]) for r in rows[:800]) != candidate["hops"]):
        raise ValueError("415 drift")
    return dict(edge_digest=hashlib.sha256(expected).hexdigest(), hops=len(expected), known=known, fresh=group(rows[800:]), rows=rows,
                signatures=[check(timers, group_rows) for group_rows in (left, right)])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("edge", "timer", "base", "probe", "coherence", "support"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
