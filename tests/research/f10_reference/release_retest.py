"""FE-F10-89: check short-evidence release on all three development protocols."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

import paired_training as triple
import union_retest as adjacent


def run(programs):
    prior = triple.evidence("88.results", "df952fe3edc801d2427f1b536277041a67e0b6bdecc143cf9fb126017c23bc52")
    traces = []
    for pure in prior["pure"]:
        traces.append(pure["bits"])
        traces.extend(r["bits"] for r in prior["rows"] if r["case"] == pure["case"])
    index = 0
    released = []

    def execute(data, n):
        nonlocal index
        buffers = []
        for exe in programs[1:] if n == 301 else programs:
            p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
            if p.stderr:
                raise ValueError("diagnostic")
            buffers.append(p.stdout)
        if buffers[-1] != buffers[-2]:
            raise ValueError("build drift")
        values = [np.frombuffer(x, dtype="=f4").reshape(n, 161) for x in buffers[:-1]]
        for x in values:
            if not np.isfinite(x).all() or not np.isin(x[:, 160], [0, 1, 2]).all():
                raise ValueError("output")
        old, new = [x[:, 160] for x in values[-2:]]
        if np.any((old != new) & (new != 0)):
            raise ValueError("non-release")
        removed = np.flatnonzero(old != new).tolist()
        if n == 201:
            bits = [int(c, 16) for c in traces[index]]
            index += 1
            if removed != [i for i, v in enumerate(bits) if v in (4, 12)]:
                raise ValueError("release positions")
            if not np.array_equal(old, [1 if v & 8 else 2 if v & 4 or v == 3 else 0 for v in bits]):
                raise ValueError("baseline positions")
        released.append(removed)
        return values, removed

    def short(_, pair, quiet, mid, high):
        hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
        data = quiet.astype("=f4").tobytes()+np.array([mid, high], dtype="=f8").tobytes()
        data += b"".join(bytes([1])+x.tobytes() for x in hops)
        values, removed = execute(data, len(hops))
        # The archived harness verifies its first output against #76 / #82.
        return [values[i][1:, :160].astype(float).ravel() for i in (0, -1)], removed

    def long(_, quiet, mid, high, payload):
        data = quiet.astype("=f4").tobytes()+np.array([mid, high], dtype="=f8").tobytes()
        values, _ = execute(data+payload, 301)
        y = values[-1][1:]
        return y[:, :160].astype(float).reshape(3, -1), y[:, 160].reshape(3, 100)

    original = adjacent.play, triple.play
    adjacent.play, triple.play = short, long
    try:
        result = dict(single=adjacent.run(programs, True), adjacent=adjacent.run(programs, False),
                      triple=triple.run(programs))
    finally:
        adjacent.play, triple.play = original
    if index != len(traces) or len(released) != 328:
        raise ValueError("coverage")
    for group in ("single", "adjacent"):
        for rows in result[group].values():
            for row in rows:
                row["removed"] = row.pop("added")
    return dict(result, released=released)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", type=Path, nargs=4)
    print(json.dumps(run(parser.parse_args().programs), allow_nan=False))
