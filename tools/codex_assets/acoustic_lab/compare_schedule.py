"""Compare decisions, residuals and complete PCM against a reference build."""
import argparse
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .echo_verify import cases, execute, packet


def timing_case():
    """Reproduce timing.c, including signed integer truncation."""
    state = 731
    ref = np.empty(160*256, dtype=np.int16)
    for i in range(len(ref)):
        state = (1664525*state+1013904223) & 0xffffffff
        ref[i] = (state >> 18)-8192
    left = np.zeros(len(ref), dtype=np.int32)
    for k in range(24):
        lag = 64+17*k
        left[lag:] += ref[:-lag]
    mic = np.column_stack((left/10, np.roll(left, 1)/12)).astype(np.int16)
    mic[0, 1] = 0
    return "timing", mic, ref


def compare(case, builds):
    name, mic, ref = case
    raw = packet(mic, ref)
    row = {}
    for program in ("echo_run", "enhance_baseline", "enhance_spatial"):
        echo = program == "echo_run"
        a, b = [execute([d / program] + (["corrected"] if echo else []), raw)[0]
                for d in builds]
        if echo:
            counts = [json.loads(p.stderr) for p in (a, b)]
            for key in ("updates", "accepted", "rejected"):
                if counts[0][key] != counts[1][key]:
                    raise ValueError((name, counts))
                row[key] = counts[0][key]
        x, y = [np.frombuffer(p.stdout, "<f8" if echo else "<i2").astype(float)
                for p in (a, b)]
        if len(x) != len(ref) * (2 if echo else 1) or x.shape != y.shape:
            raise ValueError(name)
        row[program] = float(np.max(abs(x-y)))
        row[program+"_exact"] = a.stdout == b.stdout
        if name == "timing" and not echo:
            for index, signal in enumerate((x,y)):
                checksum = 2166136261
                for sample in signal:
                    checksum = ((checksum ^ (int(sample) & 65535))*16777619) & 0xffffffff
                row[program+"_hash_"+str(index)] = checksum
    return name, row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path, nargs=2)
    parser.add_argument("--numerical", action="store_true")
    parser.add_argument("--timing", action="store_true")
    args = parser.parse_args()
    with ThreadPoolExecutor(4) as pool:
        batch = [timing_case()] if args.timing else cases()
        results = dict(pool.map(lambda case: compare(case, args.builds), batch))
    print(json.dumps(results, allow_nan=False))
    for row in results.values():
        for program in ("echo_run", "enhance_baseline", "enhance_spatial"):
            if args.numerical:
                if row[program] > (0.01 if program == "echo_run" else 1):
                    raise SystemExit(1)
            elif not row[program+"_exact"]:
                raise SystemExit(1)


if __name__ == "__main__":
    main()
