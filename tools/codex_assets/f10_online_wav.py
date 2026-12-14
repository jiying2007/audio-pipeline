"""One fixed motion segment. Two-channel 16 kHz PCM16 WAV to aligned mono WAV."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import wave

import numpy as np


def load_audio(path):
    with wave.open(str(path), "rb") as source:
        if source.getparams()[:3] != (2, 2, 16000) or source.getcomptype() != "NONE":
            raise ValueError("expected stereo PCM16 at 16000 Hz")
        n = source.getnframes()
        samples = np.frombuffer(source.readframes(n), "<i2")
        if not n or len(samples) != 2*n:
            raise ValueError("empty or incomplete input")
        return samples.reshape(-1, 2)


def calibration(quiet, motion, selected):
    if quiet.shape != (16000, 2) or motion.shape != quiet.shape:
        raise ValueError("calibration requires exactly one second per file")
    if selected.shape != (99,) or selected.dtype != bool or not selected.any():
        raise ValueError("expected 99 boolean motion flags with at least one active window")
    window = np.sqrt(np.hanning(321)[:-1])
    def power(x):
        frames = np.lib.stride_tricks.sliding_window_view(x, 320)[::160]
        return abs(np.fft.rfft(frames*window))**2

    a, b = quiet.astype(float).T
    diff = power(np.pad((a-b)/np.sqrt(2.), 160))
    common = power(np.pad((a+b)/np.sqrt(2.), 160))
    spectrum = np.median(diff, axis=0)
    spectrum[20:68] = ((diff[:, 20:68]+common[:, 20:68])/2).mean(0)
    active = power(motion[:, 0].astype(float))[selected]
    bands = np.array([active[:, lo:hi].sum(1).mean() for lo, hi in ((20, 68), (68, 150))])
    if not np.isfinite(spectrum).all() or not np.isfinite(bands).all() or min(bands) <= 0:
        raise ValueError("invalid calibration")
    return spectrum.astype("=f4").tobytes()+bands.astype("=f8").tobytes()


def process(executable, pair, header, active):
    n = len(pair)
    padding = (-n) % 160 + 160
    hops = np.pad(pair, ((0, padding), (0, 0))).astype("=f4").reshape(-1, 320)
    data = header+b"".join(bytes([int(active)])+x.tobytes() for x in hops)
    p = subprocess.run([executable.resolve(strict=True)], input=data, capture_output=True,
                       check=True, timeout=120)
    if p.stderr or len(p.stdout) != 4*162*len(hops):
        raise ValueError("invalid frontend response")
    y = np.frombuffer(p.stdout, "=f4").reshape(len(hops), 162)
    if (not np.isfinite(y).all() or not np.isin(y[:, 160], [0, 1, 2]).all()
            or not np.isin(y[:, 161], [0, 1]).all()):
        raise ValueError("invalid output")
    samples = y[1:, :160].ravel()[:n]
    if not active and (y[0].any() or y[:, 160:].any() or not np.array_equal(samples, pair[:, 0])):
        raise ValueError("bypass drift")
    return samples


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--program", type=Path, required=True)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--quiet", type=Path, help="one second stationary background")
    cli.add_argument("--motion", type=Path, help="one second motion-only background")
    cli.add_argument("--selection", type=Path, help="JSON array of 99 booleans for calibration")
    cli.add_argument("--bypass", action="store_true")
    cli.add_argument("--dry-run", action="store_true", help="check inputs without running the program")
    args = cli.parse_args()
    try:
        if sys.byteorder != "little":
            raise ValueError("little-endian host required")
        if not args.program.is_file():
            raise ValueError("missing program")
        if args.output.exists() or args.output.is_symlink():
            raise ValueError("output exists")
        pair = load_audio(args.input)
        if args.bypass:
            header = bytes(660)
        else:
            if not args.quiet or not args.motion:
                raise ValueError("supply --quiet and --motion or use --bypass")
            selected = (np.array(json.loads(args.selection.read_text())) if args.selection
                        else np.ones(99, bool))
            header = calibration(load_audio(args.quiet), load_audio(args.motion), selected)
        if args.dry_run:
            print(json.dumps(dict(frames=len(pair), executed=False)))
            return
        y = np.rint(process(args.program, pair, header, not args.bypass))
        clipped = int(((y < -32768) | (y > 32767)).sum())
        with args.output.open("xb") as target, wave.open(target, "wb") as out:
            out.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            out.writeframes(np.clip(y, -32768, 32767).astype("<i2").tobytes())
        print(json.dumps(dict(frames=len(y), clipped=clipped, bypass=args.bypass)))
    except (ValueError, OSError, EOFError, wave.Error, subprocess.SubprocessError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
