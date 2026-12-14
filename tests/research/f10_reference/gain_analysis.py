"""FE-F10-31. Fixed FULL gain interventions on registered synthetic paths."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from adapt_hold import execute, measure, probe, signals


def analyze(record, build, gains):
    mic, ref, target = signals(record["scene"])
    raw = np.column_stack((mic.reshape(400, 160), ref.reshape(400, 160))).astype(np.int16)
    metrics = {}
    peak = 0.
    for key, exe in (("base", "f10_adapt"), ("held", "f10_hold")):
        signal, _ = execute(build, exe, record["profile"], raw.tobytes())
        stream = signal[:, :323].tobytes()
        noise = None
        metrics[key] = {}
        for arm in ("unit", "ns", "res", "full"):
            result = probe(gains/("gain_"+arm), "normal", stream, 417)
            y = result[:, :160]
            if noise is not None and noise != result[:, 160:].tobytes():
                raise ValueError("noise changed")
            noise = result[:, 160:].tobytes()
            metrics[key][arm] = measure(y, target, 0, 1)
            if arm == "full" and (y.tobytes() != signal[:, 323:].tobytes() or
                                  metrics[key][arm] != record["output"][key]):
                raise ValueError("registered output changed")
            if arm == "unit":
                peak = max(peak, float(abs(y[1:]-signal[:-1, 3:163]).max()))
                if peak > 1e-5:
                    raise ValueError(f"reconstruction failed {peak}")
    attribution = {}
    for window, values in record["output"]["base"].items():
        attribution[window] = {}
        for name in values:
            u, n, r, f = (metrics["held"][arm][window][name]-metrics["base"][arm][window][name]
                          for arm in ("unit", "ns", "res", "full"))
            attribution[window][name] = dict(unit=u, ns_only=n, res_only=r, full=f,
                                             ns=(n-u+f-r)/2, res=(r-u+f-n)/2,
                                             interaction=f-n-r+u)
    return dict(backend=record["backend"], profile=record["profile"], scene=record["scene"],
                reconstruction=peak, delta=attribution, original_met=record["output"]["met"])


def run(paths):
    evidence = Path(__file__).resolve().parents[3]/"docs/research/frontend-evolution-v1/FE_F10_30.results.json"
    data = evidence.read_bytes()
    if hashlib.sha256(data).hexdigest() != "ebcb2786227f806d3f702ff4350a6d45cb0c078db791f81caf369057075cf636":
        raise ValueError("unregistered input")
    rows = []
    for row in json.loads(data)["hold"]["rows"]:
        index = ("MDF", "NLMS").index(row["backend"])
        for path in paths[index::2]:
            flags = (path/"CMakeCache.txt").read_text().splitlines()
            if ("AP_AEC_BACKEND:STRING="+row["backend"] not in flags or
                    "AP_NS_ESTIMATOR:STRING=EMA" not in flags):
                raise ValueError("build mismatch")
        rows.append(analyze(row, paths[index], paths[index+2]))
    weak = [r["delta"]["late"]["projection"] for r in rows if r["scene"] == "weak"]
    return dict(rows=rows, ns_dominates=len(weak) == 4 and all(m["ns"] > m["res"] for m in weak))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=4, help="MDF30 NLMS30 MDF31 NLMS31")
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
