"""Validation-only P.808 activity and level observations. No parameter selection."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from injection import ROOT, corpus


def clips(source):
    lock = corpus.load_lock(ROOT / "validation" / "hosted_real.datasets.lock.json")
    if lock["source_revision"] != "83b5ce8c3c8654a74fbae2d6171e11018636a5a8":
        raise ValueError("unexpected P.808 revision")
    for name in ("p808-environment-female-40s", "p808-environment-male-40s"):
        clip, = [c for c in lock["clips"] if c["id"] == name]
        raw = (source / (name + ".wav")).read_bytes()
        if (clip["scenario"] != "p808-degraded-speech" or clip["sample_rate_hz"] != 48000
                or clip["channels"] != 1 or corpus.sha256_bytes(raw) != clip["sha256"]
                or corpus.git_blob_sha1(raw) != clip["git_blob_sha1"]):
            raise ValueError("source validation failed")
        pcm, length = corpus.wav_to_mono_pcm(raw, clip)
        x = np.frombuffer(pcm, "<i2").astype(np.int16)
        if not length or len(x) != length:
            raise ValueError("missing PCM")
        yield name, np.pad(x, (48000, 48000 + (-length % 480))).tobytes()


def read(build, profile, mode, pcm):
    raw = subprocess.check_output([str(build / "f10_level"), profile, mode],
                                  input=pcm, timeout=60)
    rows = np.frombuffer(raw, np.float64).reshape(len(pcm)//960, 8)
    if not np.isfinite(rows).all() or np.any((rows[:, 3] < 0) | (rows[:, 3] > 1)):
        raise ValueError("unexpected metrics")
    return rows


def summary(rows):
    core = rows[100:-100]
    tail = np.flatnonzero(rows[-100:, 2])
    return dict(vad_frames=int(core[:, 2].sum()), tail_last_ms=int((tail[-1]+1)*10) if len(tail) else 0,
                peak=int(rows[:, 5].max()), rails=int(rows[:, 6].sum()),
                quiet_end=not bool(rows[-50:, 2].any()))


def experiment(source, mdf, nlms):
    inputs = list(clips(source))
    for name, build in (("MDF", mdf), ("NLMS", nlms)):
        if "AP_AEC_BACKEND:STRING=" + name not in (build / "CMakeCache.txt").read_text().splitlines():
            raise ValueError("backend mismatch")
        for profile in ("call", "assistant"):
            for mode in ("on", "off"):
                zero = read(build, profile, mode, bytes(200*960))
                if zero[:, [2, 4, 5, 6]].any():
                    raise ValueError("silent negative control failed")
            for clip, pcm in inputs:
                on, off = (read(build, profile, mode, pcm) for mode in ("on", "off"))
                if not np.array_equal(on[:, :2], off[:, :2]):
                    raise ValueError("AGC changed upstream metrics")
                energy = [x[100:-100, 4].sum() for x in (on, off)]
                if min(energy) <= 0:
                    raise ValueError("empty output")
                yield dict(backend=name, profile=profile, clip=clip, frames=len(on)-200,
                           energy_delta_db=10*np.log10(energy[0]/energy[1]),
                           limiter_dbfs=on[0, 7], on=summary(on), off=summary(off),
                           changed_frames=int(np.count_nonzero(on[100:-100, 2] != off[100:-100, 2])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("source", "mdf", "nlms"):
        parser.add_argument(key, type=Path)
    rows = list(experiment(**vars(parser.parse_args())))
    print(json.dumps(rows, allow_nan=False))
    raise SystemExit(0 if all(r[k]["quiet_end"] for r in rows for k in ("on", "off")) else 1)
