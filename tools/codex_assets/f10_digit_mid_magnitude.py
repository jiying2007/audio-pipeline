"""Paired phase-preserving attenuation with aligned and delayed near speech."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from f10_digit_release_sources import actions, clips, measure, status
from f10_digit_mid_average import pair_test
from f10_digit_request_gate import summary
from f10_release_waves import evidence, model, setups, waveform
from f10_short_offset import delayed


def group(lag, reference, parent, slow, fast, probe, coherence, support, archive, candidate, dry_run):
    prior = evidence("439.results", reference)["development"]["rows"]
    if not lag:
        prior = evidence("438.results", "eb5d70e4a32195a252900cbbedbe63c12b34b0ca360efe858b33a0fd89d28098")["development"]["rows"]
    programs = [candidate, Path(str(candidate)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["c83ab97ae6388881478a2e5563861f7fbb3cf213eb6febe5373270070415f670","09cf896934d6de690b038458846fbbb297fc9eddf73a8e905bfe1e062a91f515"]:
        raise ValueError("candidate identity")
    intervention = pair_test(programs, True)
    evidence("430.results", parent)
    specs = [evidence(n+".results", pin)["development"]["selected"] for n, pin in
             (("427", "987f0a9515b582aa1f09a28f65b2edb09febda21d0d0c86627ae21d3719d3faf"), ("431", "363edba9721166f4786305d39a4c6a75b7406b22ed4dded13b58f940e67d8551"))]
    timers = [[p, Path(str(p)+"san")] for p in (slow, fast, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for group in timers for p in group] != ["bc5b3eb0c06b94ab51a4b8b8dd92fac4149f1572fcca054bea65515851185c1c","4663fb3fbc86aaf5619e6875f07770ff3758571fc410b1780422c33ef06cf44a","6294d69f931152db52c816e3456f324471896ab62ae631051ed391bff3f73203","67bfab50f06e92dc87614142723db2478dec5b53e2ab562c68c56cb922fc8401","db73abeb7a4c56925bcc0d6aa4890aa615233ffc144e79b4e5179ec57ba1d201","62fec6a006deee972e885a728297ebc312b4020797bbe87d5028bdbef0e96381"]:
        raise ValueError("identity")
    models = {k: [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", k),
                  model(support, "da3eb04786af162da763d75161b5ff3da9635ce8778e48c4824bb4535416cf8d", 359, "77bdf8a39aa42ddb2aedbb4e532069a73c4ee518c3355242abf67a2015c2ae0a", k)]
              for k in (5, 13)}
    audio = clips(archive)
    if dry_run:
        return dict(files=len(audio), views=len(audio)*4)
    setup = setups([])
    start = 140*160+37

    def test(job):
        i, k, scale = job
        quiet, cal, bg, noise = setup[k, 0][:4]
        digest, original = audio[i]
        v = original*scale
        end = start+len(v)
        pair = bg.copy()
        if end+8160 > len(pair):
            raise ValueError("length")
        pair[start:end] += np.column_stack((v, np.pad(v[:-2], (2, 0)) if lag else v))
        j = np.arange(330)
        speech = ((j+2)*160 > start) & (j*160 < end)
        first = (end+159)//160
        early = slice(first, first+20)
        programs = timers[2]
        mask = waveform(programs, quiet, cal, pair, np.zeros(330, bool))[:, 160] > 0
        flags, shadow = [], []
        for m, w, cut in models[k]:
            x = m.features(pair)
            if not flags:
                features = x
            flags.append(x@w > cut)
            reduced = w.copy()
            reduced[8:12] = 0.
            shadow.append(x@reduced > cut)
        a, b = flags
        both = shadow[0] & shadow[1]
        extra = both & ~np.r_[False, both[:-1]] & ~a & ~b
        long, short = [delayed(features, spec) for spec in specs]
        requests = (a, b, extra, long, short)
        raw = np.logical_or.reduce(requests)
        active = actions(mask, *requests)
        y = waveform(programs, quiet, cal, pair, active)
        if not np.array_equal(y[:, 160] > 0, mask):
            raise ValueError("mask drift")
        metrics = measure(y, pair, noise, start, v)
        result = dict(index=i, sha256=digest, k=k, peak=scale, samples=len(v),
                      metrics=metrics, stats=status(raw, active, speech, early, metrics),
                      active=int(active[speech].sum()))
        result["paired"] = intervention(pair, requests, mask, active, y, programs, quiet, cal,
                                        noise, start, v, speech, early)
        wire = b"\x00"+b"".join(b"\x01"+row.tobytes() for row in features.astype("=f8"))
        return result, wire, long.tobytes(), short.tobytes()

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows, wires, left, right = zip(*pool.map(test, product(range(len(audio)), (5, 13), (750, 3000))))
    for spec, group, expected in zip(specs, timers, (left, right)):
        header = np.r_[spec["weights"], spec["threshold"]].astype("=f8").tobytes()
        for exe in group:
            p = subprocess.run([exe], input=header+b"".join(wires), capture_output=True,
                               check=True, timeout=30)
            if p.stderr or p.stdout != b"".join(expected):
                raise ValueError("C mismatch")
    if len(rows) != len(prior):
        raise ValueError("coverage")
    for row, aligned in zip(rows, prior):
        if any(row[k] != aligned[k] for k in ("index", "sha256", "k", "peak", "samples", "metrics", "stats", "active")):
            raise ValueError("view identity")
        if row["stats"][:4] != row["paired"]["stats"][:4]:
            raise ValueError("control drift")
    return dict(overall=summary(rows), rows=rows,
                weak=summary([r for r in rows if r["peak"] == 750]))


def evaluate(**args):
    return {str(lag): group(lag, **args) for lag in (0, 2)}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
