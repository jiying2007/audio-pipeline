"""Offline 16 kHz stereo capture + mono render to aligned mono WAV."""
import argparse
from pathlib import Path
import subprocess
import wave

import numpy as np

from .reference import cancel, correct, output_pcm, spectral

HOP = 256
RATE = 16000


def read_pcm(path, channels):
    with wave.open(str(path), "rb") as src:
        if (src.getframerate(), src.getsampwidth(), src.getnchannels(), src.getcomptype()) != (
                RATE, 2, channels, "NONE"):
            raise ValueError(f"{path}: expected {RATE} Hz PCM16, {channels} channel(s)")
        frames = src.getnframes()
        raw = src.readframes(frames+1)
        if not frames or len(raw) != frames*channels*2:
            raise ValueError(f"{path}: empty, truncated or misaligned data")
    return np.frombuffer(raw, dtype="<i2").reshape(frames, channels)


def convert(capture, render, destination, build, mode, reference=False):
    if mode not in ("baseline", "spatial"):
        raise ValueError("unknown mode")
    if destination.exists():
        raise FileExistsError(str(destination))
    name = "guard_run" if reference or render is None else "enhance"
    runner = build.resolve(strict=True)/f"{name}_{mode}"
    if not runner.is_file():
        raise FileNotFoundError(str(runner))
    mic = read_pcm(capture, 2)
    n = len(mic)
    ref = read_pcm(render, 1)[:, 0] if render else np.zeros(n, "<i2")
    if len(ref) != n:
        raise ValueError("capture and render lengths must match")
    # Flush both 256-sample stages, including the final partial input hop.
    padding = (-n) % HOP+2*HOP
    mic = np.pad(mic, ((0, padding), (0, 0)))
    ref = np.pad(ref, (0, padding))
    if render is not None and not reference:
        channels = (*mic.T, ref)
    else:
        if reference:
            residual = correct(cancel(mic, ref), ref, mic, True, 24)
            mono = output_pcm(spectral(residual))
        else:
            exe = runner.parent/"spectrum_run"
            raw = subprocess.run([str(exe)], input=mic.astype("<f8").tobytes(),
                                 capture_output=True, check=True).stdout
            if len(raw) != len(ref)*2:
                raise ValueError("spectral output length mismatch")
            mono = np.frombuffer(raw, "<i2")
        channels = (mono, ref, *mic.T) if mode == "spatial" else (mono, ref)
    packet = np.column_stack([ch.reshape(-1, HOP) for ch in channels]).astype("<i2")
    proc = subprocess.run([str(runner)], input=packet.tobytes(), capture_output=True, check=True)
    if len(proc.stdout) != 2*len(ref) or any(proc.stdout[:2*HOP]):
        raise ValueError("invalid postfilter length or delay")
    aligned = proc.stdout[4*HOP:4*HOP+2*n]
    with destination.open("xb") as output, wave.open(output, "wb") as dest:
        dest.setparams((1, 2, RATE, n, "NONE", "not compressed"))
        dest.writeframes(aligned)
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--build", type=Path, required=True, help="trusted CMake build or install/bin")
    parser.add_argument("--mode", choices=("baseline", "spatial"), default="baseline")
    parser.add_argument("--reference", action="store_true", help="use NumPy echo and spectrum for comparison")
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--render", type=Path, help="sample-aligned mono playback WAV")
    sources.add_argument("--no-render", action="store_true", help="explicitly assume no playback")
    args = parser.parse_args()
    try:
        count = convert(args.capture, args.render, args.output, args.build, args.mode, args.reference)
    except (ValueError, wave.Error, EOFError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(f"{args.mode}: {count} samples, 16000 Hz, mono PCM16, delay compensated")


if __name__ == "__main__":
    main()
