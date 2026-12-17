"""Check the actual timing input through the full partitioned ARM chains."""
import argparse
import json
from pathlib import Path

import numpy as np

from .compare_schedule import timing_case
from .echo_verify import execute, packet


def checksum(signal):
    value = 2166136261
    for sample in signal:
        value = ((value ^ (int(sample) & 65535)) * 16777619) & 0xffffffff
    return value


def check(reference, builds, emulator):
    _, mic, render = timing_case()
    raw = packet(mic, render)
    results = {}
    failed = False
    for mode in ("baseline", "spatial"):
        target = None
        rows = []
        for build in [reference, *builds]:
            cmd = [emulator, build / ("enhance_"+mode), "partitioned"]
            proc, _ = execute(cmd, raw)
            signal = np.frombuffer(proc.stdout, "<i2").astype(int)
            if len(signal) != len(render):
                raise ValueError("PCM length")
            if target is None:
                target = signal
                if checksum(target) != 2075101168:
                    raise ValueError("baseline identity")
            diff = abs(signal-target)
            rows.append(dict(build=build.name, checksum=checksum(signal),
                             different=int(np.count_nonzero(diff)), max_error=int(diff.max())))
            failed |= bool(diff.max() > 1)
        results[mode] = rows
    print(json.dumps(results))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("builds", type=Path, nargs="+")
    parser.add_argument("--emulator", required=True, type=Path)
    args = parser.parse_args()
    check(args.reference, args.builds, args.emulator)
