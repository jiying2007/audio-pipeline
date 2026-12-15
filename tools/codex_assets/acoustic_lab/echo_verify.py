"""Deterministic dual-channel echo, gap and double-talk checks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import time

import numpy as np

from .reference import cancel, correct, output_pcm, spectral


def cases():
    rng = np.random.default_rng(731)
    n = 256*80
    ref = rng.integers(-4000, 4001, n, dtype=np.int16)
    near = rng.integers(-1200, 1201, (n, 2), dtype=np.int16)
    zeros = np.zeros_like(ref)
    yield "silence", np.zeros_like(near), zeros
    yield "near", near, zeros

    def delay(x, lag):
        return np.pad(x, (lag, 0))[:n].astype(float)

    def sparse(x):
        return output_pcm(np.column_stack((0.65*delay(x, 96), 0.5*delay(x, 119))))

    mic = sparse(ref)
    yield "delay", mic, ref
    impulse = rng.normal(size=(720, 2))*np.exp(-np.arange(720)[:, None]/480)
    impulse *= 0.65/np.linalg.norm(impulse, axis=0)
    dense = output_pcm(np.column_stack([np.convolve(ref, h)[:n] for h in impulse.T]))
    yield "dense", dense, ref
    talk = dense.copy()
    talk[12800:16640] += near[12800:16640]
    yield "double_talk", talk, ref
    gap = ref.copy()
    gap[10240:14080] = 0
    yield "reference_gap", mic, gap
    change = mic.copy()
    change[12800:] = dense[12800:]
    yield "path_change", change, ref


def packet(mic, ref):
    return np.column_stack([x.reshape(-1, 256) for x in (*mic.T, ref)]).astype("<i2").tobytes()


def execute(cmd, data):
    start = time.perf_counter()
    proc = subprocess.run(cmd, input=data, capture_output=True, timeout=180, check=True)
    return proc, time.perf_counter()-start


def check(build, prefix, full=False, jobs=1):
    def one(case):
        name, mic, ref = case
        raw = packet(mic, ref)
        sparse = cancel(mic, ref)
        target = correct(sparse, ref, mic, True, 24)
        row = {}
        for kind, expected in (("sparse", sparse), ("corrected", target)):
            cmd = [*prefix, build/"echo_run", kind]
            proc, seconds = execute(cmd, raw)
            result = np.frombuffer(proc.stdout, "<f8").reshape(expected.shape)
            error = abs(result-expected)
            row[kind] = dict(json.loads(proc.stderr), max_error=float(error.max()),
                             elapsed_s=round(seconds, 6))
            if name == "reference_gap":
                row[kind]["recovery_max_error"] = float(error[14080:].max())
                part, _ = execute(cmd, raw[:3*2*14592])
                if proc.stdout[:len(part.stdout)] != part.stdout or len(part.stdout) != 14592*16:
                    raise ValueError("prefix changed")
        if full:
            mono = output_pcm(spectral(target))
            for mode in ("baseline", "spatial"):
                channels = (mono, ref, *mic.T) if mode == "spatial" else (mono, ref)
                data = np.column_stack([x.reshape(-1, 256) for x in channels]).astype("<i2")
                control, _ = execute([*prefix, build/("guard_run_"+mode)], data.tobytes())
                out, elapsed = execute([*prefix, build/("enhance_"+mode)], raw)
                a, b = [np.frombuffer(p.stdout, "<i2").astype(int) for p in (control, out)]
                if len(a) != len(ref) or len(b) != len(ref):
                    raise ValueError("length")
                row[mode] = dict(max_error=int(abs(a-b).max()), elapsed_s=round(elapsed, 6))
        return name, row

    batch = list(cases())
    if jobs > 1:
        batch.sort(key=lambda case: case[0] in ("near", "silence"))
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = dict(pool.map(one, batch))
    for cmd in ([[build/"echo_run", "corrected"]] +
                ([[build/"enhance_baseline"], [build/"enhance_spatial"]] if full else [])):
        for n in (1, 1535, 1537):
            if subprocess.run([*prefix, *cmd], input=bytes(n), capture_output=True,
                              timeout=60).returncode != 2:
                raise ValueError("truncation")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--emulator", type=Path)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    rows = check(args.build.resolve(), [args.emulator.resolve()] if args.emulator else [],
                 args.full, args.jobs)
    print(json.dumps(rows, indent=2, allow_nan=False))
    for flag in ("accepted", "rejected"):
        if not sum(row["corrected"][flag] for row in rows.values()):
            raise SystemExit(1)
    for row in rows.values():
        for key, entry in row.items():
            if entry["max_error"] > (0.01 if key in ("sparse", "corrected") else 1):
                raise SystemExit(1)


if __name__ == "__main__":
    main()
