"""FE-F10-266. Replay both fixed sparse suites with the single-tap exit."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_sparse_pair import analyze, carriers, evidence, packed, pinned, run, signals

HASHES = "15ca20f15b12a5925ae5aa7c9345e56d6e3de206ed1dfe0ac3fa665f63dc7045  mdf/f10_stream\n07a89f1f4090ee8c574997f383a2be760e10a376c9f46e69f3a5cb818cf833be  mdfsan/f10_stream\n27514647481b4af32363b294137f11c17ccf6e74ce12b0b90dc07100ecad24cb  nlms/f10_stream\n51214c999b6c2975a8fa2117883b9a14ecd77883fb4e8cd0cd13af8ac292da9b  nlmssan/f10_stream"


def evaluate(parent, root, san, dry_run):
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, {"driver_hashes": HASHES})
    suites = [evidence(name+".results", digest)["development"]["rows"] for name, digest in (
        ("264", "1af4a6d3f5df4d019643c660ee89f0e03d5c35aaf9cb09096038672e4d8cc172"),
        ("265", "cc906719b1ee09b2f1e3793ae8fa193f205089c20ff2688ec466f12a3ccb7add"))]
    if any(len(s) != 24 for s in suites):
        raise ValueError("coverage")
    if dry_run:
        return dict(views=48, controls=4)
    controls, rows, lost, worse, recovered = {}, [], [], [], []
    for suite, prior in enumerate(suites):
        for old in prior:
            backend, scene = old["backend"], old["scene"]
            key = backend, scene
            paths = [folder/(backend+("san" if san else ""))/"f10_stream"
                     for folder in (parent, root)]
            echo, ref, _ = signals(scene)

            def capture(x, cut=False):
                data = packed(echo+x, ref)
                a, b = [run(path, "call", data) for path in paths]
                if (not np.array_equal(a["audio"][:, :3], b["audio"][:, :3])
                        or not np.array_equal(a["shadow"], b["shadow"])):
                    raise ValueError("upstream")
                if cut:
                    n = 303*640
                    truncated = run(paths[1], "call", data[:n]+bytes(len(data)-n))
                    if truncated[:303].tobytes() != b[:303].tobytes():
                        raise ValueError("future dependence")
                return np.stack([a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3]]).astype(float)

            if key not in controls:
                controls[key] = capture(np.zeros_like(echo))
            control = controls[key]
            if not np.array_equal(control[1], control[2]):
                raise ValueError("different echo")
            length = old["length"]
            x = old["sign"]*carriers()["harmonic"]
            x[160*(200+length):160*210] = 0
            x[160*(300+length):] = 0
            if suite:
                x[48000:] = np.rint(x[48000:]/4)
            witness = old["windows"][1]["witness"]
            y = capture(x, witness)
            if not np.array_equal(y[:, :200], control[:, :200]):
                raise ValueError("prefix")
            row = analyze(y, control[1], x)
            if old["before"] != row["before"]:
                raise ValueError("baseline")
            i = len(rows)
            if old["after"] and not row["after"]:
                lost.append(i)
            if any(max(w["mixed"], w["paired"]) > 0 for w in row["windows"]):
                worse.append(i)
            late = row["windows"][1]
            if witness and late["voiced"] == old["windows"][1]["voiced"] and late["quiet"] <= 0:
                recovered.append(i)
            rows.append(dict(batch=264+suite, backend=backend, scene=scene,
                             length=length, sign=old["sign"], **row))
    if len(controls) != 4 or sum(r["windows"][1]["witness"] for s in suites for r in s) != 2:
        raise ValueError("missing controls or witnesses")
    return dict(met=not (lost or worse) and len(recovered) == 2, lost=lost, worse=worse,
                recovered=recovered, rows=rows)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
