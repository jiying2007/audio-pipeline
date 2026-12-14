"""FE-F10-MON-01 offline falsification of a double-talk indicator."""
import argparse
import json
import subprocess

import numpy as np


def power(frames):
    return np.mean(frames * frames, axis=1)


def observe(processor, mic, render):
    x = mic.reshape(-1, 160)
    r = render.reshape(-1, 160).astype(float)
    data = np.column_stack((x, r)).astype(np.int16).tobytes()
    raw = subprocess.check_output([processor, "call", "1"], input=data)
    y = np.frombuffer(raw, dtype=np.int16).astype(float).reshape(x.shape)
    corr = np.abs(np.mean(x * r, axis=1)) / np.sqrt(power(x) * power(r))
    residual = power(y) / power(x)
    if not np.isfinite(corr + residual).all():
        raise ValueError("invalid observation")
    return np.mean(((corr < 0.8) & (residual > 0.1))[-100:])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("processor")
    args = parser.parse_args()
    t = np.arange(64000) / 16000
    voice = 3000 * np.sin(2 * np.pi * (211 * t + 13 * t**2))
    voice[:32000] = 0
    r = np.random.RandomState(1212).randint(-9000, 9001, len(t))
    echo = np.rint(r / 4)
    jump = echo.copy()
    jump[32000:] = echo[31999:-1]
    tone = np.rint(3000 * np.sin(2 * np.pi * 320 * t)) * (t >= 2)
    rates = {name: observe(args.processor, mic, r) for name, mic in (
        ("double", echo + np.rint(voice)), ("weak", echo + np.rint(voice / 4)),
        ("echo", echo), ("jump", jump), ("tone", echo + tone))}
    accepted = (min(rates["double"], rates["weak"]) >= 0.9 and
                max(rates["echo"], rates["jump"], rates["tone"]) <= 0.05)
    print(json.dumps(dict(rates=rates, meets_local_targets=bool(accepted)), allow_nan=False))


if __name__ == "__main__":
    main()
