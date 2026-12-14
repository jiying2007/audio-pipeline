"""FE-F10-92: offline endpoint intervention, never an online candidate."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from continuous_motion import RATE, digest, drop, evidence, fixtures, score, variants


def observe(programs, pair, quiet, cal, bits, removed):
    data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], dtype="=f8").tobytes()
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(201, 320)
    data += b"".join(bytes([1])+hop.tobytes() for hop in hops)
    buffers = []
    for exe in programs:
        p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
        if p.stderr:
            raise ValueError("runtime")
        buffers.append(p.stdout)
    if buffers[1] != buffers[2] or buffers[0][:101*644] != buffers[1][:101*644]:
        raise ValueError("binary mismatch")
    a, b = [np.frombuffer(x, dtype="=f4").reshape(201, 161) for x in buffers[:2]]
    if not np.isfinite([a, b]).all() or b[101:, 160].any():
        raise ValueError("intervention")
    masks = [int(x, 16) for x in bits]
    votes = [1 if x & 8 else 2 if x & 4 or x == 3 else 0 for x in masks]
    if [i for i in range(9, 201) if all(x in (4, 12) for x in masks[i-9:i+1])] != removed:
        raise ValueError("release")
    for i in removed:
        votes[i] = 0
    if not np.array_equal(votes, a[:, 160]):
        raise ValueError("control")
    trace = []
    for i in range(101, 201):
        if i in removed:
            trace.append("R")
        elif not votes[i]:
            trace.append("-")
        elif masks[i] in (4, 12):
            trace.append("H")
        elif masks[i] & 4:
            trace.append("B")
        else:
            trace.append("O")
    return [x[1:, :160].astype(float).ravel() for x in (a, b)], "".join(trace)


def run(programs):
    prior = evidence("90.results", "9d23a98eb0c50a3357aaa776c17dc943de34c68d0dfdde68abf382d8a5262f64")["adjacent"]
    source = evidence("88.results", "df952fe3edc801d2427f1b536277041a67e0b6bdecc143cf9fb126017c23bc52")
    training = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    controls = {r["sha256"]: r for r in prior["rows"] if r["start"] == 4}
    labels = {r["sha256"]: r for r in source["rows"] if r["start"] == 4}
    windows = {(k, t): z for k, t, *z in fixtures()}
    pure, rows = [], []
    for cal in training["calibration"]:
        k = cal["case"]
        first, flags, quiet, original, filtered = windows[k, 4]
        second = windows[k, 5][0]
        if not flags.all() or not windows[k, 5][1].all():
            raise ValueError("inactive")
        noise = np.concatenate([first, second])
        ref = next(r for r in prior["drops"] if r["case"] == k and r["start"] == 5)
        bits = next(r["bits"] for r in source["pure"] if r["case"] == k)
        audio, trace = observe(programs, noise, quiet, cal, bits, ref["removed"])
        d = [drop(second, y[RATE:]) for y in audio]
        if d[0] != ref["drop"][1]:
            raise ValueError("pure drift")
        pure.append(dict(case=k, after=d, trace=trace))
        for voice in (original, filtered):
            for scale in (1, .5):
                v = voice*scale
                for mode, other in variants(v):
                    mixed = noise.copy()
                    mixed[:RATE] += np.column_stack((v, other))
                    key = digest(mixed[:RATE].astype("<f8"))
                    record, label = controls.pop(key), labels.pop(key)
                    audio, trace = observe(programs, mixed, quiet, cal, label["bits"], record["removed"])
                    d = [drop(second, y[RATE:]) for y in audio]
                    delta = score(audio[0][:RATE], v)-score(mixed[:RATE, 0], v)
                    if delta != record["delta"][1] or d[0] != record["after"][1]:
                        raise ValueError("score drift")
                    rows.append(dict(case=k, sha256=key, mode=mode, kind=label["kind"], scale=scale,
                                     delta=delta, after=d, trace=trace))
    if controls or labels or len(rows) != 64 or len(pure) != 2:
        raise ValueError("coverage")
    return dict(pure=pure, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", type=Path, nargs=3)
    print(json.dumps(run(parser.parse_args().programs), allow_nan=False))
