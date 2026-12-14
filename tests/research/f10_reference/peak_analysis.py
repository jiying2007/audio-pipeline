"""FE-F10-33. Causal peak protection, one stream per probe process."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from adapt_hold import measure
from freeze import compare, fixed, probe


def candidate(path, data):
    p = subprocess.run([path/"f10_peak", "normal"], input=data, capture_output=True,
                       timeout=45, check=True)
    output = np.frombuffer(p.stdout, np.float32).reshape(400, 417)
    if (not np.isfinite(output).all() or p.stderr.strip(b"\x01") or
            len(p.stderr) > 5*400):
        raise ValueError("unexpected trace")
    return output, len(p.stderr)


def development(path, profile, scene, original):
    data, baseline, x = fixed(path/"reference", profile, scene)
    old, y, _ = fixed(original, profile, scene)
    if old != data or y.tobytes() != baseline.tobytes():
        raise ValueError("batch 30 baseline changed")
    normal = probe(path/"reference/f10_replay", "normal", data, 417)
    if normal[:, :160].tobytes() != baseline.tobytes():
        raise ValueError("non-reproducible baseline")
    output, count = candidate(path, data)
    alternate = np.frombuffer(data, np.float32).reshape(400, 323).copy()
    alternate[250:, 3:] = 0
    changed, _ = candidate(path, alternate.tobytes())
    if output[:250].tobytes() != changed[:250].tobytes():
        raise ValueError("future affected history")
    a, b = (measure(signal, x*32768, 0, 1) for signal in (baseline, output))
    return dict(profile=profile, scene=scene, capped=count, normal=a, candidate=b,
                met=compare(scene, a, b))


def validation(path, profile, speech):
    from isolate import signals
    mic, ref, _ = signals("echo")
    mic[32000:] += speech
    pair = np.column_stack((mic.reshape(400, 160), ref.reshape(400, 160)))
    if not np.isfinite(pair).all() or abs(pair).max() > 32767:
        raise ValueError("invalid input")
    frames = probe(path/"reference/f10_fixed", profile, pair.astype(np.int16).tobytes(), 483)
    data = frames[:, :323].tobytes()
    normal = probe(path/"reference/f10_replay", "normal", data, 417)
    if normal[:, :160].tobytes() != frames[:, 323:].tobytes():
        raise ValueError("validation replay drift")
    output, count = candidate(path, data)
    x = speech[:-160]/32768
    energy = np.dot(x, x)
    if not energy:
        raise ValueError("empty window")
    row = dict(profile=profile, capped=count, dt_frames=int(frames[200:, 2].sum()))
    for key, signal in (("normal", normal), ("candidate", output)):
        y = signal[201:, :160].astype(float).ravel()
        row[key] = dict(projection=np.dot(x, y)/energy, relative_error=np.sum((x-y)**2)/energy)
    return row


def run(paths, source):
    rows = []
    for i, backend in enumerate(("MDF", "NLMS")):
        path = paths[i+2]
        for folder in (paths[i], path):
            flags = (folder/"CMakeCache.txt").read_text().splitlines()
            if ("AP_AEC_BACKEND:STRING="+backend not in flags or
                    "AP_NS_ESTIMATOR:STRING=EMA" not in flags):
                raise ValueError("unexpected build")
        for profile in ("call", "assistant"):
            if source is None:
                for scene in ("echo", "jump", "tone", "double", "weak"):
                    rows.append(dict(backend=backend, **development(path, profile, scene, paths[i])))
            else:
                from injection import sources
                for name, speech in sources(source):
                    for peak in (3000, 750):
                        rows.append(dict(backend=backend, source=name, peak=peak,
                                         **validation(path, profile, np.rint(peak*speech))))
    return dict(rows=rows, met=None if source else all(r["met"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=4, type=Path, help="MDF30 NLMS30 MDF33 NLMS33")
    parser.add_argument("--validation", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.paths, args.validation), allow_nan=False))
