"""FE-F10-STAGE-01. Synthetic host diagnostics only, no optimizer inputs."""
import argparse
import json
import subprocess

import numpy as np


def identity_check(target, output):
    if target is None:
        return None
    if (target.shape != output.shape or not target.size or target.size % 160
            or not np.isfinite(output).all() or not np.isfinite(target).all()):
        return False
    reference = target.astype(float).reshape(-1, 160)
    error = output.reshape(-1, 160) - reference
    scale = np.maximum(np.linalg.norm(reference, axis=1), 1.0)
    return bool(np.all(np.linalg.norm(error, axis=1) < 0.1 * scale))


def check_controls(signal, render):
    repeat = signal.copy()
    repeat[160:320] = repeat[:160]
    faults = [np.zeros_like(signal), signal / 2, np.roll(signal, 160),
              np.r_[np.zeros(160), signal[160:]], signal[:-160], repeat,
              render, np.full(signal.shape, np.nan)]
    if (identity_check(None, signal) is not None or not identity_check(signal, signal)
            or any(identity_check(signal, x) for x in faults)):
        raise ValueError("identity negative controls failed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("processor")
    args = parser.parse_args()
    t = np.arange(64000) / 16000
    near = np.rint(3000 * np.sin(2 * np.pi * (211 * t + 13 * t**2)))
    near[:32000] = 0
    render = np.random.RandomState(1212).randint(-9000, 9001, len(t))
    mic = near + np.rint(render / 4)
    pairs = np.column_stack((mic.reshape(-1, 160), render.reshape(-1, 160)))
    data = pairs.astype(np.int16).tobytes()
    target = near[32000:-160]
    reference = render[32000:-160]
    check_controls(target, reference)
    for profile in ("call", "assistant"):
        for i, label in enumerate(("HPF", "AEC", "RES", "NS+frequency_RES", "AGC")):
            raw = subprocess.check_output([args.processor, profile, str(i)], input=data)
            if len(raw) != 128000:
                raise ValueError("processor output length mismatch")
            offset = 32000 + (160 if i >= 3 else 0)
            y = np.frombuffer(raw, dtype=np.int16)[offset:offset + len(target)].astype(float)
            power = target @ target
            error = y - target
            print(json.dumps(dict(profile=profile, stage=label,
                                  relative_error_power=(error @ error) / power,
                                  near_gain=(y @ target) / power,
                                  render_corr=np.corrcoef(y, reference)[0, 1]),
                             allow_nan=False))


if __name__ == "__main__":
    main()
