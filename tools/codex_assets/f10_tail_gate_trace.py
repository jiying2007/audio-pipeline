"""FE-F10-271. Check the two missed weak tails against the reference gate."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_fraction_guard import decode, measure
from f10_sparse_pair import analyze, carriers, evidence, packed, pinned, run, signals


def evaluate(parent, root, san, dry_run):
    base = evidence("269.results", "b41d46ba3606d2db87b0cac29277bc1d6afd890a25bb009727350873548ef9c8")
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, base)
    delayed = evidence("270.results", "1adc990fc955eec43d0eb8e3d67cdb5fc2def052d45a28394f28775aee7e4ac7")
    anchors = {(r["backend"], 0, r["sign"]): r for r in base["development"]["rows"]
               if r["scene"] == "echo" and r["batch"] == 265 and r["length"] == 1}
    anchors.update({(r["backend"], 80, r["sign"]): r for r in delayed["development"]["rows"]
                    if r["delay"] == 80})
    if len(anchors) != 8:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=8, controls=4)
    rows = []
    for backend in ("mdf", "nlms"):
        paths = [folder/(backend+("san" if san else ""))/"f10_stream" for folder in (parent, root)]
        for delay in (0, 80):
            echo, ref, _ = signals("echo")
            if delay:
                echo[32000:] = echo[32000-delay:-delay].copy()

            def capture(x):
                data = packed(echo+x, ref)
                a, b = [run(path, "call", data) for path in paths]
                if (not np.array_equal(a["audio"][:, :3], b["audio"][:, :3])
                        or not np.array_equal(a["shadow"], b["shadow"])):
                    raise ValueError("upstream")
                return a, b, np.stack([a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3]]).astype(float)

            _, _, control = capture(np.zeros_like(echo))
            if not np.array_equal(control[1], control[2]):
                raise ValueError("echo drift at %s %d" % (backend, delay))
            for sign in (-1, 1):
                x = sign*carriers()["harmonic"]
                x[201*160:210*160] = 0
                x[301*160:] = 0
                x[48000:] = np.rint(x[48000:]/4)
                a, b, y = capture(x)
                if not np.array_equal(y[:, :200], control[:, :200]):
                    raise ValueError("prefix")
                row = analyze(y, control[1], x)
                anchor = anchors[backend, delay, sign]
                if any(anchor[k] != v for k, v in row.items()):
                    raise ValueError("anchor drift")
                bits, _ = decode(a, echo+x, ref)
                normal, _, actual = [measure(v, x, 0, 1) for v in y]
                trace = []
                for i in range(299, 303):
                    v = a["shadow"][i]
                    z = a["audio"][i+1, 2].astype(float)
                    norm = np.linalg.norm(v)*np.linalg.norm(z)
                    trace.append(dict(frame=i, bits=int(bits[i+1]),
                                      rms=float(np.sqrt(np.mean(v*v))),
                                      adjacent=bool(np.all(np.sum(a["shadow"][i-1:i+1]**2, axis=1)>160)),
                                      cosine=float(v@z/norm) if norm else None,
                                      active=bool(b["active"][i+1])))
                delta = actual["late"]["projection"]-normal["late"]["projection"]
                errors = [actual[w]["relative_error"]-normal[w]["relative_error"]
                          for w in ("onset", "late")]
                if (delta >= .03 and max(errors) <= 0) != row["after"]:
                    raise ValueError("score drift")
                rows.append(dict(backend=backend, delay=delay, sign=sign, trace=trace,
                                 passed=row["after"], delta=delta, errors=errors))
    failed = [r["trace"][1] for r in rows if not r["passed"]]
    return dict(met=len(failed) == 2 and all(bool(t["bits"] & 4) and not t["active"]
                                             for t in failed), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
