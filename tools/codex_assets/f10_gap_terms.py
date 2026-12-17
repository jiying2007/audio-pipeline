"""FE-F10-139. Direct energy decomposition for the paired reference erasures."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_gap_voice import ARMS, assess, evidence, packed, run, signals


def terms(e, y, x):
    d = y-e-x
    power = np.sum(x*x)
    result = np.array([np.sum(e*e), np.sum(d*d), 2*np.sum(e*d)])/power
    if not np.isfinite(result).all() or abs(result.sum()-np.sum((y-x)**2)/power) > 1e-10:
        raise ValueError("energy identity")
    return result


def evaluate(root, san, dry):
    assess(root, san, True)
    source = evidence("138.results", "89742b3622a6bd8bf5a20a6169f3cb595b3b0ae9ed04f34de00294baa37f3a68")["development"]
    if not source["met"] or len(source["rows"]) != 24:
        raise ValueError("prior checks")
    x = np.ones(160)
    if terms(x, x, x).tolist() != [1., 1., -2.]:
        raise ValueError("negative cross term")
    if dry:
        return dict(views=len(source["rows"]))
    rows, controls = [], {}
    for r in source["rows"]:
        backend, profile, n = r["backend"], r["profile"], r["frames"]
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        streams = {}
        for scene in ("echo", "weak"):
            mic, ref, target = signals(scene)
            ref[32000:32000+n*160] = 0
            data = packed(mic, ref)
            y = run(exe, profile, data)
            if (hashlib.sha256(data).hexdigest() != r[scene]["input_sha256"]
                    or hashlib.sha256(y.tobytes()).hexdigest() != r[scene]["output_sha256"]):
                raise ValueError("stream mismatch")
            streams[scene] = y["audio"].astype(float)
        row = dict(backend=backend, profile=profile, frames=n)
        for arm, i in ARMS.items():
            row[arm] = {}
            for name, a, b in (("onset", 200, 210), ("late", 300, 399)):
                x = target[a*160:b*160]/32768
                e, y = (streams[s][a+1:b+1, i].ravel() for s in ("echo", "weak"))
                v = terms(e, y, x)
                if (abs(np.mean(e*e)-r["echo"][arm][name]["power"]) > 1e-10 or
                        abs(v[1]-r["paired"][arm][name]["relative_error"]) > 1e-10 or
                        abs(v.sum()-r["weak"][arm][name]["relative_error"]) > 1e-10):
                    raise ValueError("score mismatch")
                key = backend, profile, arm, name
                if not n:
                    controls[key] = v
                row[arm][name] = dict(values=v.tolist(), delta=(v-controls[key]).tolist())
        rows.append(row)
    changes = np.array([r["candidate"]["onset"]["delta"] for r in rows if r["frames"]])
    total = changes.sum(axis=1)
    if len(controls) != 24 or len(total) != 20 or (total <= 0).any():
        raise ValueError("coverage")
    return dict(met=bool((2*changes[:, 0] > total).all()), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.root, args.san, args.dry_run), allow_nan=False))
