"""FE-F10-FREEZE-06. Compare paired processing on byte-identical pre-NS streams."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from isolate import signals


def probe(program, mode, data, width):
    raw = subprocess.check_output([str(program), mode], input=data, timeout=45)
    result = np.frombuffer(raw, np.float32).reshape(400, width)
    if not np.isfinite(result).all():
        raise ValueError("nonfinite probe output")
    return result


def fixed(build, profile, scene):
    mic, ref, target = signals(scene)
    data = np.column_stack((mic.reshape(-1, 160), ref.reshape(-1, 160))).astype(np.int16)
    rows = probe(build / "f10_fixed", profile, data.tobytes(), 483)
    return rows[:, :323].tobytes(), rows[:, 323:], target / 32768


def target_weights():
    target = np.pad(signals("double")[2], (160, 0))
    window = np.sin(np.pi * (np.arange(320) + 0.5) / 320)
    frames = [target[i:i+320] * window for i in range(0, 64000, 160)]
    return abs(np.fft.rfft(frames, n=512))**2


def measure(y, noise, x, weights):
    result = {}
    for name, start, stop in (("onset", 200, 210), ("late", 300, 399)):
        target = x[start*160:stop*160]
        segment = y[start+1:stop+1].astype(float).ravel()
        # Analysis frame t contains the preceding and current 10 ms input.
        w = weights[start:stop]
        stats = dict(noise=np.sum(w * noise[start:stop]) / w.sum(),
                     power=np.mean(segment**2))
        if np.any(target):
            stats.update(projection=np.sum(segment*target)/np.sum(target**2),
                         relative_error=np.sum((segment-target)**2)/np.sum(target**2))
        result[name] = stats
    return result


def compare(scene, baseline, candidate):
    windows = ("onset", "late")
    if scene in ("double", "weak"):
        ok = all(candidate[k]["relative_error"] <= baseline[k]["relative_error"]
                 for k in windows)
        if scene == "weak":
            ok &= candidate["late"]["projection"] - baseline["late"]["projection"] >= 0.03
    else:
        ok = all(candidate[k]["power"] <= baseline[k]["power"] * 10**0.03
                 for k in windows)
    return bool(ok)


def experiment(build, mcra, track=False, joint=False, residual=False):
    for folder, expected in ((build, "EMA"), (mcra, "MCRA")):
        actual = subprocess.check_output([str(folder / "f10_replay"), "--estimator"],
                                         text=True, timeout=5).strip()
        if actual != expected:
            raise ValueError(f"expected {expected}, got {actual}")
    weights = target_weights()
    rows = []
    verdict = {name: True for name in ("mcra", "posterior", "band")}
    if track:
        verdict["track"] = True
    if joint:
        verdict["joint"] = True
    if residual:
        verdict["residual"] = True
    for profile in ("call", "assistant"):
        prefix = None
        for scene in ("echo", "double", "weak", "tone", "jump"):
            data, original, target = fixed(build, profile, scene)
            if prefix is None:
                prefix = data[:200*323*4]
            if not data.startswith(prefix):
                raise ValueError("pre-onset inputs differ")
            metrics = {}
            arms = ["normal", *verdict]
            if scene in ("double", "weak"):
                arms += ["oracle-freeze", "oracle-onset"]
            for arm in arms:
                path = mcra if arm == "mcra" else build
                mode = "normal" if arm == "mcra" else arm
                result = probe(path / "f10_replay", mode, data, 417)
                y, noise = result[:, :160], result[:, 160:]
                if arm == "normal" and not np.array_equal(y, original):
                    raise ValueError(f"EMA mismatch: {profile}/{scene}, max {abs(y-original).max()}")
                if arm.startswith("oracle") and not np.array_equal(y[:200], original[:200]):
                    raise ValueError("oracle changed prefix")
                if arm == "oracle-freeze" and not np.all(noise[200:] == noise[199]):
                    raise ValueError("freeze did not hold noise estimate")
                metrics[arm] = measure(y, noise, target, weights)
                if arm == "joint":
                    controls = np.frombuffer(data, np.float32).reshape(400, 323)
                    metrics[arm]["dt_frames"] = int(controls[200:, 2].sum())
                if arm in verdict:
                    met = compare(scene, metrics["normal"], metrics[arm])
                    metrics[arm]["met"] = met
                    verdict[arm] &= met
            rows.append(dict(profile=profile, scene=scene, metrics=metrics,
                             input_sha256=hashlib.sha256(data).hexdigest()))
    return dict(rows=rows, meets_local_targets=verdict)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("mcra", type=Path)
    args = parser.parse_args()
    if args.mcra.resolve() == args.build.resolve():
        parser.error("MCRA requires an independent build")
    print(json.dumps(experiment(args.build, args.mcra), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
