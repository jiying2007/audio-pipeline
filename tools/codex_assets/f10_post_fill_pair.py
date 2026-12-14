"""Label-driven post-window intervention, used only for offline attribution."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from f10_release_transfer import labels
from f10_release_waves import evidence, measure, passed, setups, sources, waveform
from f10_trigger_interval import interval


def evaluate(pin, reference, probe, dry_run):
    def rows(batch, digest):
        return evidence(f"{batch}.results", digest)["development"]["rows"]

    def original(batch, digest):
        return {r["i"]: r for r in rows(batch, digest) if not r["off"]}

    focus = [r for r in rows(425, pin) if r["old"]["delta"] < -.3 <= r["new"]["delta"]]
    if len(focus) != 8 or any(r["off"] or r["action_diff"] for r in focus):
        raise ValueError("cohort")
    traces = {r["i"]: r for r in rows(374, reference) if not r["offset"]}
    edges = original(414, "fe941d9f2da3ebbd10882e9201fc6c9b2d61e4ad0be8036b1ca63f2fa8a90664")
    holds = original(416, "e4d228f47260d916a6936f279cd7208dbd563940069781cf518beaa75d9a6c80")
    inputs = rows(243, "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")
    meta = rows(127, "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")
    probes = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in probes] != ["db73abeb7a4c56925bcc0d6aa4890aa615233ffc144e79b4e5179ec57ba1d201","62fec6a006deee972e885a728297ebc312b4020797bbe87d5028bdbef0e96381"]:
        raise ValueError("binary identity")
    if dry_run:
        return dict(n=len(focus))
    setup, load = setups([]), sources()
    results = []
    for row in focus:
        i = row["i"]
        trace = traces[i]
        start, lead = trace["start"], trace["lead"]
        quiet, cal, _, noise, _, voices = setup[trace["k"], lead]
        src = meta[i-136] if i >= 136 else None
        voice = src["scale"]*voices[("original", "mid").index(src["kind"])] if src else .5*voices[1]
        pair, digest = load(i)
        if digest != inputs[i]["sha256"]:
            raise ValueError("input")
        speech, post = labels(start, lead)
        bits = np.frombuffer(zlib.decompress(bytes.fromhex(trace["trace"])), "u1")
        mask, x, y = bits >> 2, (bits & 2) != 0, (bits & 1) != 0
        active = interval(mask, x & y, y, 18) | (x & (mask > 0))
        for source in (edges, holds):
            active[source[i]["changed"]] ^= True
        before = waveform(probes, quiet, cal, pair, active)
        original_score = measure(before, pair, noise, start, voice)
        allowed = before[:, 160] > 0
        if (original_score != row["new"] or holds[i]["new"][:4] != row["after"][:4]
                or active[speech].any() != row["after"][1]
                or active[post[:20]].any() != row["after"][3] or (active & ~allowed).any()):
            raise ValueError("425 drift")
        filled = active.copy()
        filled[post] = allowed[post]
        diff = filled ^ active
        after = waveform(probes, quiet, cal, pair, filled)
        stable = ~(diff | np.r_[False, diff[:-1]])
        if (diff[speech].any() or not np.array_equal(before[:, 160], after[:, 160])
                or before[stable].tobytes() != after[stable].tobytes()):
            raise ValueError("intervention drift")
        new = measure(after, pair, noise, start, voice)
        missing = np.flatnonzero(diff[post])
        raw, error, request = row["after"][:3]
        timely = bool(filled[post[:20]].any())
        results.append(dict(i=i, before=original_score, after=new, open20=int(allowed[post[:20]].sum()),
                            available=int(allowed[post].sum()), added=len(missing),
                            first=int(missing[0]) if missing.size else None, timely=timely,
                            acoustic=all(passed(new)), request=request,
                            joint=not raw and not error and request and timely and all(passed(new))))
    return dict(rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pin")
    cli.add_argument("reference")
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
