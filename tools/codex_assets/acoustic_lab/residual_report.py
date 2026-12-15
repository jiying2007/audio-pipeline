"""Descriptive measurements on the frozen synthetic echo examples."""
import argparse
import json
from pathlib import Path

import numpy as np

from .echo_verify import cases, execute, packet


def report(build, partitioned=False, candidate_only=False):
    signals = {name: (mic, ref) for name, mic, ref in cases()}
    windows = {
        "delay": [(11520, 20480)],
        "dense": [(11520, 20480)],
        "reference_gap": [(10240, 14080), (14080, 20480)],
        "path_change": [(12800, 20480)],
        "double_talk": [(12800, 16640)],
    }
    rows = []
    modes = ("corrected", "partitioned") if partitioned else ("sparse", "corrected")
    if candidate_only:
        modes = ("partitioned",)
    for name, spans in windows.items():
        mic, ref = signals[name]
        for kind in modes:
            proc, _ = execute([build.resolve()/"echo_run", kind], packet(mic, ref))
            out = np.frombuffer(proc.stdout, "<f8").reshape(mic.shape)
            for start, stop in spans:
                x = mic[start:stop].astype(float)
                y = out[start:stop]
                row = dict(case=name, mode=kind, start=start, stop=stop)
                if name == "double_talk":
                    near = x-signals["dense"][0][start:stop]
                    row["near_projection"] = float(np.sum(y*near)/np.sum(near**2))
                    x, y = x-near, y-near
                row["attenuation_db"] = float(10*np.log10((np.sum(x*x)+1)/(np.sum(y*y)+1)))
                rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--partitioned", action="store_true")
    args = parser.parse_args()
    print(json.dumps(report(args.build, args.partitioned), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
