"""FE-F10-10-V. Validation-only P.808 injection, without audio exports."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from freeze import probe
from isolate import signals

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "validation" / "tools"))
import build_hosted_real_corpus as corpus


def sources(folder):
    lock = corpus.load_lock(ROOT / "validation" / "hosted_real.datasets.lock.json")
    if lock["source_revision"] != "83b5ce8c3c8654a74fbae2d6171e11018636a5a8":
        raise ValueError("P.808 revision drift")
    for name in ("p808-math1", "p808-math2"):
        clip, = [c for c in lock["clips"] if c["id"] == name]
        data = (folder / (name + ".wav")).read_bytes()
        if (clip["scenario"] != "p808-created-speech" or clip["sample_rate_hz"] != 16000
                or corpus.sha256_bytes(data) != clip["sha256"]
                or corpus.git_blob_sha1(data) != clip["git_blob_sha1"]):
            raise ValueError("invalid source: " + name)
        pcm, _ = corpus.wav_to_mono_pcm(data, clip)
        x = np.frombuffer(pcm, "<i2")[:32000].astype(float)
        peak = np.max(np.abs(x))
        if not peak:
            raise ValueError("silent source")
        yield name, np.pad(x / peak, (0, 32000-len(x)))


def measure(folder, profile, target):
    echo, ref, _ = signals("echo")
    echo[32000:] += target
    data = np.column_stack((echo.reshape(-1, 160), ref.reshape(-1, 160)))
    if np.max(np.abs(data)) > 32767:
        raise ValueError("PCM overflow")
    frames = probe(folder / "f10_fixed", profile, data.astype(np.int16).tobytes(), 483)
    fixed = frames[:, :323].tobytes()
    x = target[:-160] / 32768
    energy = np.dot(x, x)
    if not energy:
        raise ValueError("empty scoring window")
    result = dict(dt_frames=int(frames[200:, 2].sum()))
    for arm in ("normal", "joint"):
        out = probe(folder / "f10_replay", arm, fixed, 417)[:, :160]
        if arm == "normal" and not np.array_equal(out, frames[:, 323:]):
            raise ValueError("EMA replay drift")
        y = out[201:].astype(float).ravel()
        result[arm] = dict(projection=np.dot(x, y)/energy,
                           relative_error=np.sum((x-y)**2)/energy)
    return result


def experiment(source, mdf, nlms):
    if mdf.resolve() == nlms.resolve():
        raise ValueError("two distinct builds required")
    for backend, folder in (("MDF", mdf), ("NLMS", nlms)):
        config = (folder / "CMakeCache.txt").read_text().splitlines()
        if "AP_AEC_BACKEND:STRING=" + backend not in config or "AP_NS_ESTIMATOR:STRING=EMA" not in config:
            raise ValueError("unexpected build")
    for name, signal in sources(source):
        for peak in (3000, 750):
            for backend, folder in (("MDF", mdf), ("NLMS", nlms)):
                for profile in ("call", "assistant"):
                    yield dict(source=name, peak=peak, backend=backend, profile=profile,
                               **measure(folder, profile, np.rint(signal*peak)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("source", "mdf", "nlms"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(list(experiment(args.source, args.mdf, args.nlms)), allow_nan=False))
