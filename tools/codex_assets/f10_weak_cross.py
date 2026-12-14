"""FE-F10-273. Test removing only the weak branch sign constraint."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_fraction_guard import decode, measure
from f10_sparse_pair import analyze, carriers, evidence, packed, pinned, run, signals


def evaluate(parent, root, san, dry_run):
    base = evidence("269.results", "b41d46ba3606d2db87b0cac29277bc1d6afd890a25bb009727350873548ef9c8")
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, {"driver_hashes": "6a339bb343e0ea24d60f7a260776515ccaadb7bec2e3006fca419a58597dbbed  mdf/f10_stream\n82fd3ce259482a2f8b231b2564bbc46450905f1bfda3d7d31ed24d8924885434  mdfsan/f10_stream\nc3e9cf95d20bc7c5b6ae522678f24662f58635766f991ab64ca69efdff044efb  nlms/f10_stream\n101248753a51e97fbdc44ce69699bb4c21d461cb2037e483f3e099e7f00cf6e5  nlmssan/f10_stream"})
    delayed = evidence("270.results", "1adc990fc955eec43d0eb8e3d67cdb5fc2def052d45a28394f28775aee7e4ac7")
    anchors = {(r["backend"], 0, r["sign"]): r for r in base["development"]["rows"]
               if r["scene"] == "echo" and r["batch"] == 265 and r["length"] == 1}
    anchors.update({(r["backend"], r["delay"], r["sign"]): r for r in delayed["development"]["rows"]
                    if r["delay"] in (1, 80)})
    if len(anchors) != 12:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=12, controls=6)
    rows = []
    for backend in ("mdf", "nlms"):
        paths = [folder/(backend+("san" if san else ""))/"f10_stream" for folder in (parent, root)]
        for delay in (0, 1, 80):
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
                if anchor["before"] != row["before"]:
                    raise ValueError("anchor drift")
                if delay == 80 and sign == 1:
                    cut = 302*640
                    data = packed(echo+x, ref)
                    shorter = run(paths[1], "call", data[:cut]+bytes(len(data)-cut))
                    if shorter[:302].tobytes() != b[:302].tobytes():
                        raise ValueError("future dependence")
                bits, _ = decode(a, echo+x, ref)
                normal, _, actual = [measure(v, x, 0, 1) for v in y]
                delta = actual["late"]["projection"]-normal["late"]["projection"]
                change = [now[key]-old[key] for now, old in zip(row["windows"], anchor["windows"])
                          for key in ("mixed", "paired")]
                rows.append(dict(backend=backend, delay=delay, sign=sign, delta=delta,
                                 change=change, previous=anchor["after"], bits=int(bits[301]),
                                 active=bool(b["active"][301]), **row))
    lost = [i for i, r in enumerate(rows) if r["previous"] and not r["after"]]
    worse = [i for i, r in enumerate(rows)
             if any(max(w["mixed"], w["paired"]) > 0 for w in r["windows"])]
    recovered = [i for i, r in enumerate(rows) if not r["previous"] and r["after"]]
    target = next(r for r in rows if (r["backend"], r["delay"], r["sign"]) == ("mdf", 80, 1))
    return dict(met=target["after"] and not (lost or worse), lost=lost, worse=worse,
                recovered=recovered, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
