"""FE-F10-66: offline projection decomposition with two fixed frame ceilings."""
import argparse
import json
from pathlib import Path

import numpy as np

from local_lag import align, energy, inputs, packed, probe, protocol


def geometry(x, y):
    scale = np.sqrt(energy(x))*np.sqrt(energy(y))
    dot = (x.astype(float)*y).sum(1)
    cosine = np.divide(dot, scale, out=np.zeros_like(dot), where=scale > 0)
    return scale, cosine


def decompose(x, base, internal, out, active):
    total = energy(x).sum()
    if not total or not np.isfinite([x, base, internal, out]).all():
        raise ValueError("invalid window")
    a, u = geometry(x, base)
    b, v = geometry(x, out)
    cap = np.minimum(a, geometry(x, internal)[0])*10**.015
    magnitude = (b-a)*(u+v)/2
    direction = (v-u)*(a+b)/2
    rows = {}
    for key, mask in (("all", np.ones(len(x), bool)), ("on", active), ("off", ~active)):
        row = dict(frames=int(mask.sum()))
        for name, values in dict(magnitude=magnitude, direction=direction, delta=b*v-a*u,
                                 same=b-a*u, dual=cap-a*u, original=a*10**.015-a*u).items():
            row[name] = values[mask].sum()/total
        if (abs(row["magnitude"]+row["direction"]-row["delta"]) > 1e-10 or
                np.any(np.diff([row["delta"], row["same"], row["dual"], row["original"]]) < -1e-10)):
            raise ValueError("geometry")
        rows[key] = row
    return rows


def check():
    x = np.eye(2)
    y = -x.copy()
    y[0] = 0
    r = decompose(x, x, x, y, np.array([True, False]))
    if r["all"]["delta"] != -1.5 or r["on"]["same"] != -.5 or r["off"]["direction"] != -1:
        raise ValueError("zero or reversal")


def run(paths):
    fixed = protocol.evidence("65.results", "cae09d32d6a5894477490ba0efb45113ce3d0e22fb89b602e3c9b680cf6788c1")["development"]["dynamic"]
    reference = protocol.evidence("62.results", "282e83c60919a5131ef19af533682611d2950ad917cdf41c2f9aacad16993ace")["development"]["rows"]

    def index(rows):
        return {(r["case"], r["backend"], r["profile"]): r for r in rows if r["scene"] == "weak"}

    controls, expected, rows = index(reference), index(fixed), []
    for case, mic, ref, target, _ in inputs("weak"):
        aligned, _ = align(mic, ref)
        for backend, path in zip(("MDF", "NLMS"), paths):
            for profile in ("call", "assistant"):
                key = case, backend, profile
                raw = probe(path, profile, packed(mic, ref))
                data = raw if np.array_equal(ref, aligned) else probe(path, profile, packed(mic, aligned))
                base = raw["samples"][:, 0]
                normal, _, _, out = data["samples"].transpose(1, 0, 2)
                a, b = [protocol.measure(v, target, 0, 1) for v in (base, out)]
                old = expected.pop(key)
                if (a != controls.pop(key)["normal"] or b != old["candidate"]
                        or np.any(energy(out) > np.minimum(energy(base), energy(normal))*10**.03)
                        or protocol.compare("weak", a, b) != old["met"]):
                    raise ValueError("drift or ceiling")
                row = dict(case=case, backend=backend, profile=profile, met=old["met"])
                for label, start, end in (("onset", 200, 210), ("late", 300, 399)):
                    s = slice(start+1, end+1)
                    x = target.reshape(400, 160)[start:end]/32768
                    row[label] = decompose(x, base[s], normal[s], out[s], data["on"][s] == 1)
                    if abs(row[label]["all"]["delta"]-(b[label]["projection"]-a[label]["projection"])) > 1e-10:
                        raise ValueError("projection mismatch")
                rows.append(row)
    if controls or expected or len(rows) != 28:
        raise ValueError("coverage")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=2, type=Path)
    check()
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
