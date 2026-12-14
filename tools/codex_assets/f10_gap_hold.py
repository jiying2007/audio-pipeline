"""FE-F10-141. Known reference-erasure flags control only the AEC coefficient update."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_voice import ARMS, compare, evidence, measure, packed, run, signals


def packet(data, n):
    return b"".join(data[i*640:(i+1)*640] + bytes([int(200 <= i < 200+n)])
                    for i in range(400))


def negative(exe):
    for tail in (b"", b"\x02"):
        p = subprocess.run([exe, "call"], input=bytes(640)+tail, capture_output=True, timeout=40)
        if p.returncode != 11 or p.stdout or p.stderr:
            raise ValueError("missing or illegal flag accepted")


def assess(root, san, dry):
    prior = evidence("138.results", "89742b3622a6bd8bf5a20a6169f3cb595b3b0ae9ed04f34de00294baa37f3a68")["development"]
    if dry:
        return dict(views=2*len(prior["rows"]))
    rows = []
    checked = set()
    for r in prior["rows"]:
        backend, profile, n = r["backend"], r["profile"], r["frames"]
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        if exe not in checked:
            negative(exe)
            checked.add(exe)
        row = dict(backend=backend, profile=profile, frames=n)
        for scene in ("echo", "weak"):
            mic, ref, x = signals(scene)
            ref[32000:32000+160*n] = 0
            data = packed(mic, ref)
            control = run(exe, profile, packet(data, 0))
            if (hashlib.sha256(data).hexdigest() != r[scene]["input_sha256"] or
                    hashlib.sha256(control.tobytes()).hexdigest() != r[scene]["output_sha256"]):
                raise ValueError("unmarked control drift")
            y = run(exe, profile, packet(data, n))
            end = 200 if n else 400
            if y[:end].tobytes() != control[:end].tobytes():
                raise ValueError("pre-gap drift")
            scores = {k: measure(y["audio"][:, i], x, 0, 1) for k, i in ARMS.items()}
            delta = {}
            for window in ("onset", "late"):
                new = scores["candidate"][window]
                old = r[scene]["candidate"][window]
                delta[window] = (10*np.log10(new["power"]/old["power"]) if scene == "echo"
                                 else new["relative_error"]-old["relative_error"])
            row[scene] = dict(scores, delta=delta, met=compare(scene, scores["normal"], scores["candidate"]),
                              output_sha256=hashlib.sha256(y.tobytes()).hexdigest())
        rows.append(row)
    if len(rows) != 24:
        raise ValueError("coverage")
    original = all(r[k]["met"] for r in rows for k in ("echo", "weak"))
    safe = all(max(r["echo"]["delta"].values()) <= .3 and max(r["weak"]["delta"].values()) <= 0
               for r in rows)
    gain = any(r["echo"]["delta"]["onset"] <= -1 for r in rows)
    return dict(met=bool(original and safe and gain), original=original, safe=bool(safe),
                gain=bool(gain), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(assess(args.root, args.san, args.dry_run), allow_nan=False))
