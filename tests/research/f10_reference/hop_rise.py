"""FE-F10-98. Reuse #97's independent condition audit with a power-rise exit."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from burst_rise import trace
from decision_audit import adjacent, bursts, check, conditions, triple, votes


def expected(bits, q):
    if len(q) != len(bits)-9:
        raise ValueError("alignment")
    events = [i for i in range(10, len(bits)) if q[i-9] > 2 and q[i-9] > 2*q[i-10]]
    # Add a hold exit to the interval oracle. Keep the original vote priorities.
    adjusted = bits.copy()
    for i in events:
        if bits[i] in (5, 13):
            adjusted[i] |= 2
    return votes(adjusted, 19)


def run(control, candidate):
    check()
    for last, value in ((4., 0), (4.01, 2)):
        if expected([4]*19+[5], [1.]*9+[2., last])[-1] != value:
            raise ValueError("strict growth")
    prior = triple.evidence("97.results", "5e203f56600467d4363807b7354171eb5b94e6a028d6c32e3d854103b81e541f")["records"]
    old = triple.evidence("90.results", "9d23a98eb0c50a3357aaa776c17dc943de34c68d0dfdde68abf382d8a5262f64")["released"]
    records = []

    def execute(exe, data):
        p = subprocess.run([exe], input=data, capture_output=True, timeout=30, check=True)
        y = np.frombuffer(p.stdout, dtype="=f4").reshape(-1, 161)
        if p.stderr or not np.isfinite(y).all():
            raise ValueError("output")
        return y

    def observe(quiet, mid, high, payload):
        data = quiet.astype("=f4").tobytes()+np.array([mid, high], dtype="=f8").tobytes()+payload
        i = len(records)
        if hashlib.sha256(data).hexdigest() != prior[i]["sha256"]:
            raise ValueError("fixture drift")
        y = execute(candidate, data)
        bits = conditions(payload, mid, high)
        # Extend only after the existing flush, preserving all causal prefixes.
        n = len(bits)
        padded = payload+(bytes([1])+bytes(1280))*(301-n)
        q = trace(padded, mid, high)["q"][:n-9]
        positions = expected(bits, q)
        if not np.array_equal(y[:, 160], positions):
            raise ValueError(("decision", i, np.flatnonzero(y[:, 160] != positions).tolist()))
        removed = [j for j, b in enumerate(bits) if b & 4 and not positions[j]]
        if i < len(old) and not set(old[i]) <= set(removed):
            raise ValueError("lost release")
        records.append(dict(output=hashlib.sha256(y.tobytes()).hexdigest(),
                            restored=np.flatnonzero(np.asarray(positions) != votes(bits, 19)).tolist()))
        return data, y, removed

    def short(_, pair, quiet, mid, high):
        hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
        data, y, removed = observe(quiet, mid, high, b"".join(bytes([1])+hop.tobytes() for hop in hops))
        return [v[1:, :160].astype(float).ravel() for v in (execute(control, data), y)], removed

    def long(_, quiet, mid, high, payload):
        _, y, _ = observe(quiet, mid, high, payload)
        return y[1:, :160].astype(float).reshape(3, -1), y[1:, 160].reshape(3, 100)

    original = adjacent.play, triple.play, bursts.play
    adjacent.play, triple.play, bursts.play = short, long, long
    try:
        result = dict(single=adjacent.run([], True), adjacent=adjacent.run([], False),
                      triple=triple.run([]), bursts=bursts.run([], check_first=False))
    finally:
        adjacent.play, triple.play, bursts.play = original
    if len(records) != 460:
        raise ValueError("coverage")
    for k in ("single", "adjacent"):
        for group in result[k].values():
            for row in group:
                row["removed"] = row.pop("added")
    return dict(result, records=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.control, args.candidate), allow_nan=False))
