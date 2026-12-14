"""Fail closed on delayed or missed route changes, even with near-end interference."""
import argparse
import json
from pathlib import Path
import subprocess


def verify(executable):
    rows = subprocess.check_output([str(executable)], text=True, timeout=45).splitlines()
    if len(rows) != 4:
        raise ValueError("incomplete route exercise")
    evidence = []
    for line, key in zip(rows, (("0.00", 200), ("0.00", 600), ("0.30", 200), ("0.30", 600))):
        gain, frame, delay, jumps, resets = line.split()
        if (gain, int(frame)) != key:
            raise ValueError("unexpected condition")
        delay, jumps, resets = int(delay), int(jumps), int(resets)
        met = (delay == 40 and jumps == resets == 0 if int(frame) == 200
               else 75 <= delay <= 85 and jumps == resets == 1)
        evidence.append(dict(gain=float(gain), frame=int(frame), delay_ms=delay,
                             jumps=jumps, resets=resets, met=met))
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", type=Path)
    result = verify(parser.parse_args().executable.resolve())
    print(json.dumps(result))
    raise SystemExit(0 if all(row["met"] for row in result) else 1)
