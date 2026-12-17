"""FE-F10-62: one-factor dynamic shadow-estimation stress, no tuning."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from rolling_path import packed, protocol, sparse


def inputs(scene):
    mic, raw, target = protocol.signals(scene)
    t = np.arange(len(raw))
    frame = t//160
    zero = np.zeros(400, dtype=int)
    yield "static", mic, raw, target, zero
    color = raw+0.8*protocol.shift(raw, 1)
    color = np.rint(color*np.linalg.norm(raw)/np.linalg.norm(color))
    yield "color", np.rint(color/4)+target, color, target, zero
    delay = np.maximum(0, (frame-200)//10+1)
    yield "moving", np.rint(raw[t-delay]/4)+target, raw, target, delay[::160]
    gain = np.where((frame >= 200) & (frame//10 % 2 == 0), .125, .25)
    yield "gain", np.rint(raw*gain)+target, raw, target, zero
    delay = (frame >= 320)*240
    yield "jump240", np.rint(raw[t-delay]/4)+target, raw, target, delay[::160]
    noise = np.rint(np.random.RandomState(62).normal(0., 300., len(raw)))
    yield "noise", mic+noise, raw, target, zero
    observed = raw.copy()
    observed[320*160:325*160] = 0
    yield "gap", mic, observed, target, zero


def probe(exe, profile, data):
    p = subprocess.run([exe, profile], input=data, capture_output=True, check=True, timeout=45)
    dtype = np.dtype([("samples", "=f4", (4, 160)), ("residual", "=f8", 160), ("on", "=f8")])
    parts = np.frombuffer(p.stdout, dtype).reshape(400)
    if p.stderr:
        raise ValueError("invalid trace")
    return parts


def run(paths):
    source = protocol.evidence("61.results", "4441fbf7470aae6d471601afcab354cd7cee62b58bfad1c5b4d0a0d11b4a5b40")
    controls = {(r["backend"], r["profile"], r["scene"]): r
                for r in source["development"]["rows"] if r["scene"] in ("weak", "echo")}
    rows, diagnostics, refs = [], [], {}
    for scene in ("echo", "weak"):
        for case, mic, ref, x, lag in inputs(scene):
            data = packed(mic, ref)
            if scene == "echo":
                refs[case] = (mic, ref)
            elif not np.array_equal(mic-x, refs[case][0]) or not np.array_equal(ref, refs[case][1]):
                raise ValueError("unpaired inputs")
            trace = []
            y = sparse(mic, ref, trace)
            estimates = np.array([k for k, _ in trace])
            if estimates.shape != (389,):
                raise ValueError("fit coverage")
            gaps = {}
            for start, end in ((320, 325), (325, 335)):
                region = slice(start*160, end*160)
                err = (y.ravel()-x)[region]
                playback = protocol.signals("echo")[0] if case in ("gap", "noise") else mic-x
                gaps[str(start)] = np.sum(err**2)/np.sum(playback[region]**2)
            diag = dict(scene=scene, case=case, sha256=hashlib.sha256(data).hexdigest(),
                        wrong=int(np.sum(estimates[289:388] != lag[300:399])),
                        residual_fraction=gaps, lags=estimates[289:388].tolist())
            for backend, path in zip(("MDF", "NLMS"), paths):
                for profile in ("call", "assistant"):
                    parts = probe(path, profile, data)
                    base, peak, parent, out = parts["samples"].transpose(1, 0, 2)
                    on = parts["on"]
                    ceiling = (base.astype(float)**2).sum(1)*10**.03
                    delta = np.max(abs(parts["residual"]-y))
                    if (not np.isfinite(delta) or delta > 1e-7 or
                            not np.isfinite(parts["samples"]).all() or
                            not np.isin(on, [0., 1.]).all() or
                            np.any((out.astype(float)**2).sum(1) > ceiling) or
                            np.any((on == 1) & ((peak.astype(float)**2).sum(1) <= ceiling)) or
                            out[on == 0].tobytes() != parent[on == 0].tobytes()):
                        raise ValueError("stream contract")
                    a, b, c = [protocol.measure(v, x, 0, 1) for v in (base, parent, out)]
                    if case == "static":
                        old = controls.pop((backend, profile, scene))
                        if (a, b, c) != (old["normal"], old["parent"], old["candidate"]):
                            raise ValueError("static control drift")
                    rows.append(dict(scene=scene, case=case, backend=backend, profile=profile,
                                     normal=a, parent=b, candidate=c, max_error=delta,
                                     active=int(on[301:400].sum()), met=protocol.compare(scene, a, c)))
            diagnostics.append(diag)
    if controls or len(rows) != 56:
        raise ValueError("coverage")
    return dict(rows=rows, diagnostics=diagnostics, met=all(r["met"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=2, type=Path)
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
