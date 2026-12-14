"""Fixed synthetic F10 diagnostics. No corpus inputs and no optimizer."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np


def signals(scene):
    time = np.arange(64000) / 16000
    render = np.random.RandomState(1212).randint(-9000, 9001, len(time))
    near = np.zeros(len(time))
    echo = np.rint(render / 4)
    voice = 3000 * np.sin(2 * np.pi * (211 * time + 13 * time**2))
    if scene in ("double", "weak"):
        near[32000:] = np.rint(voice[32000:] * (0.25 if scene == "weak" else 1))
    elif scene == "jump":
        echo[32000:] = echo[31999:-1]
    elif scene == "tone":
        echo[32000:] += np.rint(3000 * np.sin(2 * np.pi * 320 * time[32000:]))
    elif scene == "interference":
        echo[32000:] += np.rint(voice[32000:])
    elif scene != "echo":
        raise ValueError(scene)
    return echo + near, render, near


def run(program, args, mic, render, dtype):
    if mic.shape != (64000,) or render.shape != mic.shape:
        raise ValueError("expected four seconds of mono audio")
    pair = np.column_stack((mic.reshape(-1, 160), render.reshape(-1, 160)))
    if not np.isfinite(pair).all() or pair.min() < -32768 or pair.max() > 32767:
        raise ValueError("invalid PCM input")
    data = pair.astype(np.int16).tobytes()
    command = program if isinstance(program, list) else [str(program)]
    raw = subprocess.check_output([*command, *args], input=data, timeout=45)
    y = np.frombuffer(raw, dtype=dtype).astype(float)
    if y.shape != (64000,) or not np.isfinite(y).all():
        raise ValueError("invalid probe output")
    return y


def factorial(program):
    region = slice(32000, 63840)
    for profile in ("call", "assistant"):
        for scene in ("double", "weak", "echo"):
            mic, render, near = signals(scene)
            target = near[region]
            results = {}
            for arm in ("1", "flat", "ns", "freq", "3"):
                y = run(program, [profile, arm], mic, render, np.int16)
                y = y[:-160] if arm == "1" else y[160:]
                if arm == "1":
                    baseline = y
                elif arm == "flat":
                    difference = np.max(abs(y - baseline))
                    if difference > 2:
                        raise ValueError(f"unity reconstruction error {difference}")
                y = y[region]
                if scene == "echo":
                    results[arm] = dict(rms_pcm=np.sqrt(np.mean(y**2)))
                else:
                    power = np.sum(target**2)
                    results[arm] = dict(gain=np.sum(y * target) / power,
                                        error=np.sum((y - target)**2) / power)
            yield dict(profile=profile, scene=scene, unity_error=difference, arms=results)


def gap_test(program):
    for scene in ("echo", "weak", "jump"):
        mic, render, near = signals(scene)
        for length in (1, 2, 3, 10, 100):
            end = 32000 + 160 * length
            errors = {}
            for arm in ("intact", "zero", "pause"):
                y = run(program, [arm, str(length)], mic, render, np.float32)
                if arm == "intact":
                    prefix = y[:32000]
                elif not np.array_equal(prefix, y[:32000]):
                    raise ValueError("prefix changed")
                error = (y - near / 32768)**2
                errors[arm] = [np.mean(error[32000:end]), np.mean(error[end:end + 8000])]
            delta = 10 * np.log10(np.maximum(errors["pause"], 1e-20) /
                                  np.maximum(errors["zero"], 1e-20))
            yield dict(scene=scene, length=length, mse=errors,
                       gap_db=delta[0], recovery_db=delta[1])


def monitor():
    rates = {}
    for scene in ("double", "weak", "echo", "jump", "tone", "interference"):
        mic, render, _ = signals(scene)
        ref = np.column_stack((render, np.r_[0, render[:-1]])).astype(float)
        active = []
        for end in range(48160, 64001, 160):
            x = ref[end - 1600:end]
            y = mic[end - 1600:end]
            beta = np.linalg.lstsq(x, y, rcond=None)[0]
            error = y - x @ beta
            active.append(error @ error > 0.05 * (y @ y))
        rates[scene] = np.mean(active)
    if rates["double"] != rates["interference"]:
        raise ValueError("identical inputs produced inconsistent rates")
    return rates


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("experiment", choices=("stage", "gap", "monitor"))
    args = parser.parse_args()
    if args.experiment == "monitor":
        rates = monitor()
        ok = min(rates["double"], rates["weak"]) >= 0.90 and max(
            rates[k] for k in ("echo", "jump", "tone", "interference")) <= 0.05
        result = dict(rates=rates, meets_local_targets=bool(ok))
    else:
        program = args.build / ("f10_stages" if args.experiment == "stage" else "f10_gap")
        rows = list((factorial if args.experiment == "stage" else gap_test)(program))
        result = dict(probe_sha256=hashlib.sha256(program.read_bytes()).hexdigest(), rows=rows)
        if args.experiment == "gap":
            values = [row["recovery_db"] for row in rows]
            result["meets_local_targets"] = bool(max(values) <= 0.3 and min(values) <= -1)
    print(json.dumps(result, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
