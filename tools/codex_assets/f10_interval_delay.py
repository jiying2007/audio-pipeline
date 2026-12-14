"""FE-F10-270. Vary only the post-jump delay in the weak tail."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_sparse_pair import analyze, carriers, evidence, packed, pinned, run, signals


def evaluate(parent, root, san, dry_run):
    base = evidence("269.results", "b41d46ba3606d2db87b0cac29277bc1d6afd890a25bb009727350873548ef9c8")
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, base)
    anchors = {(r["backend"], r["sign"]): r for r in base["development"]["rows"]
               if r["scene"] == "jump" and r["batch"] == 265 and r["length"] == 1}
    if len(anchors) != 4:
        raise ValueError("anchors")
    if dry_run:
        return dict(views=24, controls=12)
    rows, failures = [], []
    for backend in ("mdf", "nlms"):
        paths = [folder/(backend+("san" if san else ""))/"f10_stream" for folder in (parent, root)]
        for delay in (1, 80, 159, 160, 161, 319):
            echo, ref, _ = signals("echo")
            echo[32000:] = echo[32000-delay:-delay].copy()

            def capture(x):
                data = packed(echo+x, ref)
                a, b = [run(path, "call", data) for path in paths]
                if (not np.array_equal(a["audio"][:, :3], b["audio"][:, :3])
                        or not np.array_equal(a["shadow"], b["shadow"])):
                    raise ValueError("upstream")
                return np.stack([a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3]]).astype(float)

            control = capture(np.zeros_like(echo))
            if not np.array_equal(control[1], control[2]):
                raise ValueError("echo drift at %s %d" % (backend, delay))
            for sign in (-1, 1):
                x = sign*carriers()["harmonic"]
                x[201*160:210*160] = 0
                x[301*160:] = 0
                x[48000:] = np.rint(x[48000:]/4)
                y = capture(x)
                if not np.array_equal(y[:, :200], control[:, :200]):
                    raise ValueError("prefix")
                row = analyze(y, control[1], x)
                if delay == 1 and any(anchors[backend, sign][k] != v for k, v in row.items()):
                    raise ValueError("anchor drift")
                if ((row["before"] and not row["after"])
                        or any(max(w["mixed"], w["paired"]) > 0 for w in row["windows"])):
                    failures.append(len(rows))
                rows.append(dict(backend=backend, delay=delay, sign=sign, **row))
    return dict(met=not failures, failures=failures, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
