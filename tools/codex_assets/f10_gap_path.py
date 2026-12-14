"""FE-F10-140. Observe the synchronous AEC call before mono storage is reused."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_voice import FRAME, evidence, packed, signals


def run(exe, profile, data):
    p = subprocess.run([exe, profile], input=data, capture_output=True, check=True, timeout=40)
    trace = np.frombuffer(p.stderr, np.float32).reshape(400, 642)
    y = np.frombuffer(p.stdout, FRAME).reshape(400)
    if (not np.isfinite(trace).all() or not np.isin(trace[:, -2:], (0, 1)).all()
            or not np.isfinite(y["audio"]).all() or not np.isfinite(y["shadow"]).all()):
        raise ValueError("trace protocol")
    return trace, y


def power(x):
    return (x.astype(float)**2).mean(1)


def first(a, b):
    change = np.flatnonzero(np.any(a != b, axis=1))
    return int(change[0]) if len(change) else None


def evaluate(root, san, dry):
    old = evidence("138.results", "89742b3622a6bd8bf5a20a6169f3cb595b3b0ae9ed04f34de00294baa37f3a68")["development"]
    if not old["met"] or len(old["rows"]) != 24:
        raise ValueError("controls")
    if dry:
        return dict(views=2*len(old["rows"]))
    rows, controls = [], {}
    for r in old["rows"]:
        backend, profile, n = r["backend"], r["profile"], r["frames"]
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        for scene in ("echo", "weak"):
            mic, ref, _ = signals(scene)
            ref[32000:32000+160*n] = 0
            data = packed(mic, ref)
            z, y = run(exe, profile, data)
            if (hashlib.sha256(data).hexdigest() != r[scene]["input_sha256"] or
                    hashlib.sha256(y.tobytes()).hexdigest() != r[scene]["output_sha256"]):
                raise ValueError("observation changed inputs or outputs")
            x = dict(mic=z[:, :160], ref=z[:, 160:320], estimate=z[:, 320:480],
                     residual=z[:, 480:640], normal=y["audio"][:, 0], final=y["audio"][:, 3])
            if not np.array_equal(x["ref"], ref.reshape(400, 160)/32768):
                raise ValueError("reference alignment")
            key = backend, profile, scene
            if not n:
                controls[key] = x, z, y
            base, before, out = controls[key]
            if (not np.array_equal(x["mic"], base["mic"]) or z[:200].tobytes() != before[:200].tobytes()
                    or y[:200].tobytes() != out[:200].tobytes()):
                raise ValueError("prefix or microphone changed")
            onset, late = {}, {}
            for name, v in x.items():
                delay = int(name in ("normal", "final"))
                energy = power(v)
                onset[name] = energy[200+delay:210+delay].tolist()
                late[name] = float(energy[300+delay:399+delay].mean())
            rows.append(dict(backend=backend, profile=profile, scene=scene, frames=n,
                             first={k: first(v, base[k]) for k, v in x.items()},
                             flags=z[200:210, -2:].astype(int).tolist(), onset=onset, late=late,
                             trace_sha256=hashlib.sha256(z.tobytes()).hexdigest(),
                             first_up=bool(onset["residual"][0] > power(base["residual"])[200]),
                             onset_up=bool(sum(onset["residual"]) > sum(power(base["residual"])[200:210]))))
    tests = [r for r in rows if r["scene"] == "echo" and r["frames"]]
    if len(tests) != 20 or len(controls) != 8:
        raise ValueError("coverage")
    return dict(met=all(r["first_up"] and r["onset_up"] for r in tests), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.root, args.san, args.dry_run), allow_nan=False))
