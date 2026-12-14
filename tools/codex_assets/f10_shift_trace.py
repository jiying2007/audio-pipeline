"""Arithmetic audit for the frozen FE-F10-291 onset experiment."""
import subprocess

import numpy as np


def traced(program, buf):
    p = subprocess.run([program, "3"], input=buf, timeout=45, capture_output=True, check=True)
    audio = np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160)
    audit = np.frombuffer(p.stderr, "=f4").reshape(2, 5, 2, 160)
    if not np.isfinite(audio).all() or not np.isfinite(audit).all():
        raise ValueError("nonfinite")
    return audio.astype(float), audit


def verify(before, after, audit):
    residual, shift = audit[:, :, 0], audit[:, :, 1]
    if residual.tobytes() != before.astype("=f4").tobytes():
        raise ValueError("residual drift")
    if (residual - shift).tobytes() != after.astype("=f4").tobytes():
        raise ValueError("subtraction drift")
    # Check float64 has enough precision for the exact float32 difference.
    exact = residual.astype(float) - shift
    if not np.array_equal(exact + shift, residual) or not np.array_equal(residual - exact, shift):
        raise ValueError("insufficient precision")
    return shift, after - exact


def attribute(clean, mixed, difference):
    if clean[0].tobytes() != mixed[0].tobytes():
        raise ValueError("shift drift")
    if not np.array_equal(mixed[1] - clean[1], difference):
        raise ValueError("unexplained paired change")
    return [int(np.count_nonzero(d)) for d in difference]


def negative_check():
    z = np.zeros((2, 5, 160))
    trace = np.zeros((2, 5, 2, 160), dtype="=f4")
    trace[0, 0, 1, 0] = 1
    try:
        verify(z, z, trace)
    except ValueError as error:
        if str(error) == "subtraction drift":
            return
        raise
    raise ValueError("undetected correction mutation")
