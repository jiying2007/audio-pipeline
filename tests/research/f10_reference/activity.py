"""DT-11. Verify actual activity inputs and every hangover transition."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from isolate import signals


def observe(build, profile, scene, original):
    mic, ref, near = signals("double" if scene == "positive" else scene)
    if scene == "positive":
        mic += 7*near
    pcm = np.column_stack((mic.reshape(-1, 160), ref.reshape(-1, 160)))
    if np.max(np.abs(pcm)) > 32767:
        raise ValueError("overflow")
    data = pcm.astype(np.int16).tobytes()
    p = subprocess.run([str(build / "f10_activity"), profile], input=data,
                       check=True, capture_output=True, timeout=45)
    for folder in (original, build):
        if p.stdout != subprocess.check_output([str(folder / "f10_fixed"), profile], input=data, timeout=45):
            raise ValueError("observer changed output")
    trace = np.frombuffer(p.stderr, np.float32).reshape(400, 9)
    if not np.isfinite(trace).all():
        raise ValueError("nonfinite activity")
    m, r, sm, sr, threshold, length, remaining, far, flag = trace.T
    instant = m / (r + np.float32(1e-12))
    smooth = sm / (sr + np.float32(1e-12))
    attack = (far > 0) & (smooth > threshold) & (instant > threshold*np.float32(0.90))
    hold = (far > 0) & (instant > threshold*np.float32(0.72))
    counter = 0
    for i in range(len(trace)):
        if attack[i]:
            counter = length[i]
        elif counter and not hold[i]:
            counter -= 1
        if counter != remaining[i] or flag[i] != bool(counter and far[i]):
            raise ValueError("hangover mismatch")
    if scene == "positive" and not flag[200:].any():
        raise ValueError("positive control failed")
    return dict(profile=profile, scene=scene, threshold=float(threshold[0]),
                instant_max=float(instant[200:].max()), smooth_max=float(smooth[200:].max()),
                far=int(far[200:].sum()), attack=int(attack[200:].sum()),
                hold=int(hold[200:].sum()), active=int(flag[200:].sum()))


def experiment(folder, original):
    return [observe(folder, profile, scene, original) for profile in ("call", "assistant")
            for scene in ("echo", "double", "weak", "tone", "jump", "positive")]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("original", type=Path)
    args = parser.parse_args()
    print(json.dumps(experiment(args.build.resolve(), args.original.resolve()), allow_nan=False))
