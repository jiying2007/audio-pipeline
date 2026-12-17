"""Post-filter comparison on the frozen gap onset views."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_gain import controls, replay
from f10_gap_voice import compare, measure


def packet(x, flags):
    return b"".join(bytes([int(f)])+a.tobytes() for f, a in zip(flags, x.astype("=f4")))


def filter_output(exe, data, code=0):
    p = subprocess.run([exe], input=data, capture_output=True, timeout=40)
    if p.stderr or p.returncode != code:
        raise ValueError("filter protocol")
    if not code:
        y = np.frombuffer(p.stdout, "=f4").reshape(400, 160)
        if not np.isfinite(y).all():
            raise ValueError("nonfinite")
        return y


def gain(x):
    return x.astype("=f4") * np.float32(.875)


def check(exe, oracle):
    x = np.ones((400, 160))
    flags = np.zeros(400, dtype=int)
    data = packet(x, flags)
    for raw, code in ((data[:-1], 2), (data+b"x", 8), (b"\x02"+data[1:], 2)):
        filter_output(exe, raw, code)
    flags[-1] = 1
    if not np.array_equal(filter_output(exe, packet(x, flags)), x):
        raise ValueError("premature response")
    flags[-2] = 1
    if not np.array_equal(filter_output(exe, packet(x, flags))[-1:], oracle(x[-1:])):
        raise ValueError("last frame")


def evaluate(root, exe, san, dry, oracle=gain):
    old = controls(root, san)
    if dry:
        return dict(views=2*len(old))
    check(exe, oracle)
    rows = []
    for r in old:
        n = r["frames"]
        row = dict(backend=r["backend"], profile=r["profile"], frames=n)
        flags = np.zeros(400, dtype=int)
        flags[200:200+n] = 1
        outputs = {}
        for scene in ("echo", "weak"):
            x, target, normal = replay(root, san, r, scene)
            if not np.array_equal(filter_output(exe, packet(x, flags*0)), x):
                raise ValueError("bypass")
            y = filter_output(exe, packet(x, flags))
            expected = x.astype("=f4")
            if n:
                expected[201:201+n] = oracle(x[201:201+n])
            if y.tobytes() != expected.tobytes():
                raise ValueError("frame oracle")
            outputs[scene] = y.astype(float)
            if np.any((outputs[scene]**2).sum(1) > (normal**2).sum(1)*10**.03):
                raise ValueError("ceiling")
            score = measure(outputs[scene], target, 0, 1)
            changes = {}
            for w in ("onset", "late"):
                a, b = score[w], r[scene]["candidate"][w]
                changes[w] = (10*np.log10(a["power"]/b["power"]) if scene == "echo"
                              else a["relative_error"]-b["relative_error"])
            row[scene] = dict(score=score, delta=changes, sha256=hashlib.sha256(y.tobytes()).hexdigest(),
                              met=compare(scene, r[scene]["normal"], score))
        paired = measure(outputs["weak"]-outputs["echo"], target, 0, 1)
        row["paired_delta"] = {w: {k: paired[w][k]-r["paired"]["candidate"][w][k]
                                   for k in ("projection", "relative_error")} for w in paired}
        rows.append(row)
    original = all(r[k]["met"] for r in rows for k in ("echo", "weak"))
    safe = all(max(r["weak"]["delta"].values()) <= 0 and max(r["echo"]["delta"].values()) <= .3
               for r in rows)
    benefit = any(r["echo"]["delta"]["onset"] <= -1 for r in rows)
    paired_safe = all(v["relative_error"] <= 0 for r in rows for v in r["paired_delta"].values())
    return dict(met=bool(original and safe and benefit and paired_safe), original=original,
                safe=bool(safe), benefit=bool(benefit), paired_safe=paired_safe, rows=rows)


def main(oracle=gain):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("filter", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.root, args.filter, args.san, args.dry_run, oracle), allow_nan=False))


if __name__ == "__main__":
    main()
