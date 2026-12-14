"""FE-F10-15. Synthetic inputs only, aggregates only."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import subprocess

import numpy as np

from meeting import compare

ROW = np.dtype([("metrics", "=f8", 8), ("pcm", "=i2", 160)])


def signal(seed, amplitude, noise):
    t = np.arange(128000) / 16000
    label = (t % 4 >= 2)
    scale = {"low": 80, "high": 400, "up": np.where(t < 3, 80, 400),
             "down": np.where(t < 6, 400, 80)}[noise]
    mic = np.random.RandomState(seed).normal(size=t.size) * scale
    mic += amplitude * label * np.sin(2*np.pi*(211*t + 13*t**2))
    if np.abs(mic).max() >= 32767:
        raise ValueError("input saturation")
    return np.rint(mic).astype("=i2").tobytes(), label[::160]


def run(program, profile, arm, pcm):
    raw = subprocess.check_output([program, profile, arm], input=pcm)
    output = np.frombuffer(raw, ROW).reshape(800)
    metrics = output["metrics"]
    if not np.isfinite(metrics).all() or not np.isin(metrics[:, 2], [0, 1]).all():
        raise ValueError("invalid probe metrics")
    return metrics[:, 2:4], output["pcm"]


def case(folder, profile, pcm, labels):
    base, audio = run(folder / "f10_post", profile, "on", pcm)
    control, _ = run(folder / "f10_post", profile, "off", pcm)
    pre, candidate = run(folder / "f10_pre", profile, "on", pcm)
    if not np.array_equal(audio, candidate) or not np.array_equal(pre, control):
        raise ValueError("PCM or pre-gain VAD invariant broken")
    result = compare(labels, base[:, 0].astype(bool), pre[:, 0].astype(bool))
    before = result.pop("off")
    after = result.pop("on")
    return dict(result, post=before, pre=after,
                pcm_sha256=hashlib.sha256(audio.tobytes()).hexdigest(),
                passed=after["f1"] >= .8 and after["recall"] >= max(.6, before["recall"])
                and after["false_positive_rate"] <= min(.4, before["false_positive_rate"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mdf", type=Path)
    parser.add_argument("nlms", type=Path)
    args = parser.parse_args()
    results = []
    for backend, folder in [("MDF", args.mdf), ("NLMS", args.nlms)]:
        cache = (folder / "CMakeCache.txt").read_text().splitlines()
        if "AP_AEC_BACKEND:STRING=" + backend not in cache or "AP_NS_ESTIMATOR:STRING=EMA" not in cache:
            raise ValueError("build mismatch")
        for target in ["f10_post", "f10_pre"]:
            for size, expected in [(0, 8), (319, 4), (321, 4)]:
                p = subprocess.run([folder / target, "call", "on"], input=bytes(size),
                                   stdout=subprocess.DEVNULL)
                if p.returncode != expected:
                    raise ValueError("invalid input accepted")
        for seed, a, noise, profile in itertools.product(
                [151, 152], [750, 3000], ["low", "high", "up", "down"], ["call", "assistant"]):
            pcm, labels = signal(seed, a, noise)
            results.append(dict(backend=backend, seed=seed, amplitude=a, noise=noise,
                                profile=profile, input_sha256=hashlib.sha256(pcm).hexdigest(),
                                **case(folder, profile, pcm, labels)))
    met = all(r["passed"] for r in results) and any(r["added_fp"] < r["lost_fp"] for r in results)
    print(json.dumps(dict(met=met, results=results), allow_nan=False))


if __name__ == "__main__":
    main()
