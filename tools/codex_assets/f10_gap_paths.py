"""FE-F10-148. Replay the locked first-frame bypass across development paths."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_gap_filter import check, filter_output, packet
from f10_gap_skip_first import skip_first
from f10_gap_voice import assess, compare, evidence, measure, packed, run, signals
from short_path import shift


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stimulus(scene, path, n):
    mic, ref, target = signals(scene)
    echo = mic - target
    paths = {"original": echo, "lag37": shift(echo, 37), "lag240": shift(echo, 240),
             "two": echo + np.rint(shift(echo, 37)/2), "negative": -echo}
    ref[32000:32000+160*n] = 0
    return packed(paths[path]+target, ref), target


def trial(stream, exe, path, old):
    n = old["frames"]
    flags = np.zeros(400, dtype=int)
    flags[200:200+n] = 1
    row = {key: old[key] for key in ("backend", "profile", "frames")}
    controls, before, after = {}, {}, {}
    for scene in ("echo", "weak"):
        data, x = stimulus(scene, path, n)
        raw = run(stream, row["profile"], data)["audio"].astype(float)
        base = raw[:, 3]
        y = filter_output(exe, packet(base, flags))
        expected = base.astype("=f4")
        if n:
            expected[201:201+n] = skip_first(base[201:201+n])
        if y.tobytes() != expected.tobytes():
            raise ValueError("mask or filter drift")
        before[scene], after[scene] = base, y.astype(float)
        normal, prior, score = [measure(a, x, 0, 1) for a in (raw[:, 0], base, after[scene])]
        controls[scene] = dict(input_sha256=digest(data), normal=normal, prior=prior,
                               met=compare(scene, normal, prior))
        delta = {}
        for w in ("onset", "late"):
            a, b = score[w], prior[w]
            delta[w] = (10*np.log10(a["power"]/b["power"]) if scene == "echo"
                        else a["relative_error"]-b["relative_error"])
        if np.any((after[scene]**2).sum(1) > (raw[:, 0]**2).sum(1)*10**.03):
            raise ValueError("frame ceiling")
        row[scene] = dict(score=score, delta=delta, sha256=digest(y.tobytes()),
                          met=compare(scene, normal, score))
    p, q = [measure(a["weak"]-a["echo"], x, 0, 1) for a in (before, after)]
    row["paired_delta"] = {w: {k: q[w][k]-p[w][k] for k in ("projection", "relative_error")}
                           for w in p}
    if path == "original" and row != old:
        raise ValueError("147 score drift")
    return dict(row, controls=controls, paired_prior=p)


def evaluate(root, exe, san, dry):
    assess(root, san, True)
    old = evidence("147.results", "ec7cb6a98649903612c8e8f7a54b0ed3e2d9bfd5c513149e3d948f972890dac0")
    hashes = {Path(p).name: h for h, p in (s.split() for s in old["binary_sha256"].splitlines())}
    if digest(exe.read_bytes()) != hashes["gainsan" if san else "gain"]:
        raise ValueError("filter identity")
    paths = ("original", "lag37", "lag240", "two", "negative")
    if dry:
        return dict(views=2*len(paths)*len(old["development"]["rows"]))
    check(exe, skip_first)
    results = {}
    for path in paths:
        rows = []
        for control in old["development"]["rows"]:
            stream = root/(control["backend"].lower()+("san" if san else ""))/"f10_stream"
            rows.append(trial(stream, exe, path, control))
        original = all(r[s]["met"] for r in rows for s in ("echo", "weak"))
        safe = all(max(r["weak"]["delta"].values()) <= 0 and max(r["echo"]["delta"].values()) <= .3
                   for r in rows)
        benefit = any(r["echo"]["delta"]["onset"] <= -1 for r in rows)
        paired_safe = all(v["relative_error"] <= 0 for r in rows for v in r["paired_delta"].values())
        results[path] = dict(met=bool(len(rows) == 24 and original and safe and benefit and paired_safe),
                             original=original, safe=bool(safe), benefit=bool(benefit),
                             paired_safe=paired_safe, rows=rows)
    return dict(met=all(v["met"] for v in results.values()), paths=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("filter", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    print(json.dumps(evaluate(args.root, args.filter, args.san, args.dry_run), allow_nan=False))
