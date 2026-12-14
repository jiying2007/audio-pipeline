"""FE-F10-32. Swap posterior operands after both estimators have run."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from adapt_hold import execute, measure, signals


def negative(exe):
    header = np.zeros(323, np.float32)
    header[0] = 0.1
    for pair, expected in (([], 7), ([-1, 0], 8), ([1, np.nan], 8),
                           ([np.inf, 1], 8), ([0, 1], 8), ([1e38, 0], 9)):
        result = subprocess.run([exe, "normal"], capture_output=True, timeout=10,
                                input=header.tobytes()+np.array(pair, np.float32).tobytes())
        if result.returncode != expected or result.stdout or result.stderr:
            raise ValueError("invalid pair accepted or unexpected diagnostic")


def replay(exe, signal, pair):
    packet = np.column_stack((signal[:, :323], pair.reshape(400, 514)))
    result = subprocess.run([exe, "normal"], input=packet.tobytes(),
                            capture_output=True, check=True, timeout=45)
    output = np.frombuffer(result.stdout, np.float32).reshape(400, 417)
    bins = np.frombuffer(result.stderr, np.float32).reshape(400, 257, 3)
    if not np.isfinite(output).all() or not np.isfinite(bins).all():
        raise ValueError("nonfinite trace")
    return output, bins


def analyze(row, build, exe):
    mic, ref, target = signals(row["scene"])
    raw = np.column_stack((mic.reshape(400, 160), ref.reshape(400, 160))).astype(np.int16)
    paths = [execute(build, name, row["profile"], raw.tobytes())[0]
             for name in ("f10_adapt", "f10_hold")]
    native = [replay(exe, x, np.full((400, 257, 2), -1, np.float32)) for x in paths]
    if native[0][1][:200].tobytes() != native[1][1][:200].tobytes():
        raise ValueError("pre-intervention operands differ")
    metrics = {}
    for i, signal in enumerate(paths):
        original, observed = native[i]
        if original[:, :160].tobytes() != signal[:, 323:].tobytes():
            raise ValueError("native mismatch")
        for p in range(2):
            for n in range(2):
                pair = np.stack((native[p][1][:, :, 0], native[n][1][:, :, 1]), axis=-1)
                out, trace = replay(exe, signal, pair)
                if (trace.tobytes() != observed.tobytes() or
                        out[:, 160:].tobytes() != original[:, 160:].tobytes() or
                        out[:200].tobytes() != original[:200].tobytes() or
                        (i == p == n and out.tobytes() != original.tobytes())):
                    raise ValueError("counterfactual altered controls")
                metrics[i, p, n] = measure(out, target, 0, 1)

    delta = {}
    for window, values in row["delta"].items():
        delta[window] = {}
        for name, prior in values.items():
            by_path = []
            for i in range(2):
                a, b, c, d = [metrics[i, p, n][window][name]
                              for p, n in ((0, 0), (1, 0), (0, 1), (1, 1))]
                by_path.append(dict(start=a, end=d, power=(b-a+d-c)/2,
                                    noise=(c-a+d-b)/2, interaction=d-b-c+a))
            base, held = by_path
            power = (base["power"]+held["power"])/2
            noise = (base["noise"]+held["noise"])/2
            rest = (held["start"]-base["start"]+held["end"]-base["end"])/2
            if abs(power+noise+rest-prior["full"]) > 1e-10:
                raise ValueError("failed to recover batch 31")
            delta[window][name] = dict(power=power, noise=noise, remaining=rest,
                                       base=base, held=held)
    return dict(backend=row["backend"], profile=row["profile"], scene=row["scene"],
                original_met=row["original_met"], delta=delta)


def run(paths):
    evidence = Path(__file__).resolve().parents[3]/"docs/research/frontend-evolution-v1/FE_F10_31.results.json"
    data = evidence.read_bytes()
    if hashlib.sha256(data).hexdigest() != "7df2b119f8fa706c41b52ab6862a971f4290e55364405e28d029bca4bd3699d4":
        raise ValueError("unregistered input")
    for i, path in enumerate(paths):
        backend = ("MDF", "NLMS")[i % 2]
        flags = (path/"CMakeCache.txt").read_text().splitlines()
        if ("AP_AEC_BACKEND:STRING="+backend not in flags or
                "AP_NS_ESTIMATOR:STRING=EMA" not in flags):
            raise ValueError("build mismatch")
        if i >= 2:
            negative(path/"f10_posterior")
    rows = []
    for row in json.loads(data)["gain"]["rows"]:
        i = ("MDF", "NLMS").index(row["backend"])
        rows.append(analyze(row, paths[i], paths[i+2]/"f10_posterior"))
    weak = [r["delta"]["late"]["projection"] for r in rows if r["scene"] == "weak"]
    return dict(rows=rows, noise_dominates=len(weak) == 4 and
                all(m["noise"] > max(0, m["power"]) for m in weak))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=4, help="MDF30 NLMS30 MDF32 NLMS32")
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
