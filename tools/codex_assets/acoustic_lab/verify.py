"""Deterministic synthetic spectral checks. No recordings or external services."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np

from .reference import cancel, correct, spectral, output_pcm
from .wav import convert, read_pcm


def cases():
    rng = np.random.default_rng(73)
    n = 256*96
    x = rng.integers(-8000, 8000, n).astype(float)
    yield "silence", np.zeros((n, 2))
    yield "full_scale", np.tile([[-32768., -32768.], [32767., 32767.]], (n//2, 1))
    yield "common", np.column_stack((x, x))
    yield "opposite", np.column_stack((x, -x))
    yield "offset", np.column_stack((x, np.r_[0., x[:-1]]))
    y = rng.normal(0., 1200., n)
    yield "independent", np.column_stack((x, y))
    y[:n//3] = x[:n//3]
    y[-n//3:] = 0.
    yield "transition", np.column_stack((x, y))
    mic, ref = echo()
    yield "echo_residual", correct(cancel(mic, ref), ref, mic, True, 24)


def echo():
    rng = np.random.default_rng(538)
    n = 256*64
    ref = rng.integers(-2000, 2000, n, dtype=np.int16)
    mic = rng.integers(-100, 100, (n, 2), dtype=np.int16)
    mic[96:] += ref[:-96, None]//2
    mic[-1] = 12000
    return mic, ref


def compare(command):
    def run(x):
        p = subprocess.run(command, input=x.astype("<f8").tobytes(),
                           capture_output=True, check=True, timeout=60)
        if len(p.stdout) != 2*len(x):
            raise ValueError("output length")
        return np.frombuffer(p.stdout, "<i2")

    results = {}
    for name, pair in cases():
        actual = run(pair)
        expected = output_pcm(spectral(pair))
        error = abs(actual.astype(int)-expected)
        if name == "transition":
            for hops in (1, 32, 33, 52, 64):
                if not np.array_equal(run(pair[:256*hops]), actual[:256*hops]):
                    raise ValueError("prefix")
        results[name] = dict(max_error=int(error.max()), different=int(np.count_nonzero(error)),
                             samples=len(actual), sha256=hashlib.sha256(actual.tobytes()).hexdigest())
    for blob in (bytes(4095), bytes(4097), np.full(512, np.nan, dtype="<f8").tobytes()):
        if subprocess.run(command, input=blob, capture_output=True, timeout=60).returncode != 2:
            raise ValueError("invalid input accepted")
    return results


def files(build):
    mic, ref = echo()
    rows = {}
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        for name, data in (("mic", mic), ("ref", ref[:, None])):
            with wave.open(str(root/(name+".wav")), "wb") as f:
                f.setparams((data.shape[1], 2, 16000, len(data)-1, "NONE", ""))
                f.writeframes(data[1:].astype("<i2").tobytes())
        for mode in ("baseline", "spatial"):
            waves = []
            for reference in (False, True):
                output = root/f"{mode}-{reference}.wav"
                convert(root/"mic.wav", root/"ref.wav", output, build, mode, reference)
                waves.append(read_pcm(output, 1).astype(int))
            if len(waves[0]) != len(mic)-1 or abs(waves[0][-1, 0]) < 1000:
                raise ValueError("tail")
            rows[mode] = int(abs(waves[0]-waves[1]).max())
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--san", type=Path)
    parser.add_argument("--arm", type=Path)
    parser.add_argument("--emulator", type=Path)
    args = parser.parse_args()
    if bool(args.arm) != bool(args.emulator):
        parser.error("supply both --arm and --emulator")
    commands = {"host": [args.build.resolve()/"spectrum_run"]}
    if args.san:
        commands["san"] = [args.san.resolve()]
    if args.arm:
        commands["arm"] = [args.emulator.resolve(), args.arm.resolve()/"spectrum_run"]
    runs = {k: compare(cmd) for k, cmd in commands.items()}
    wav = files(args.build)
    print(json.dumps(dict(spectrum=runs, wav_max_error=wav), indent=2))
    if max(wav.values()) > 1 or any(v["max_error"] > 1 for r in runs.values() for v in r.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
