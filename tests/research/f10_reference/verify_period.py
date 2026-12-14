"""Reconstruct the spectral confirmation independently and reject malformed inputs."""
import argparse
from pathlib import Path
import subprocess

import numpy as np

from freeze import fixed
from period import period


def peak_bins(x):
    # Eight non-overlapping samples per decimated point. History before frame zero is absent.
    y = x.astype(float).reshape(400, 20, 8).mean(axis=2).ravel()
    peaks = np.full(400, np.nan)
    for i in range(19, 400):
        part = y[(i-19)*20:(i+1)*20]
        power = abs(np.fft.rfft(part*np.hanning(400), 512))**2
        k = 1+np.argmax(power[1:-1])
        if power.sum() <= 1e-20 or power[k] < power.sum()/4:
            continue
        a, b, c = np.log(power[k-1:k+2]+1e-30)
        if max(a,c) <= b and a+c < 2*b:
            peaks[i] = k + .5*(a-c)/(a+c-2*b)
    return peaks


def confirm(x):
    peaks = peak_bins(x)
    mask = np.zeros(400, bool)
    mask[39:] = abs(peaks[39:]-peaks[19:-20]) >= 1
    return mask


def check(folder):
    program = folder/"f10_replay"
    for profile in ("call", "assistant"):
        for scene in ("echo", "jump", "tone", "weak", "double"):
            data, _, _ = fixed(folder, profile, scene)
            x = np.frombuffer(data, np.float32).reshape(400, 323)
            _, first = period(program, data, "filtered")
            _, actual = period(program, data, "moving")
            expected = confirm(x[:, 3:163]) & first.astype(bool)
            if not np.array_equal(expected, actual):
                raise ValueError(f"FFT mismatch: {profile}/{scene}")
    for mode in ("filtered", "moving"):
        for raw, code in ((data[:-1], 3), (data+b"x", 6),
                          (np.float32(np.nan).tobytes()+data[4:], 4),
                          (data[:4]+np.float32(2).tobytes()+data[8:], 4)):
            p = subprocess.run([program, mode], input=raw, capture_output=True, timeout=45)
            if p.returncode != code:
                raise ValueError("wrong error for invalid stream")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path, nargs="+")
    for build in parser.parse_args().builds:
        check(build)
        print(build, "10 gate comparisons and 8 rejection checks passed")
