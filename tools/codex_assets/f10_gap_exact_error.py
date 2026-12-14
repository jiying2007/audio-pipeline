"""Paired weak-signal error, exact decomposition over the correction window."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, paired, read


def split_error(before, after, x, start, stop):
    e = [F(float(y))-F(float(t)) for y, t in zip(before.flat, x.flat)]
    d = [F(float(y))-F(float(z)) for y, z in zip(after.flat, before.flat)]
    energy = sum(F(float(t))**2 for t in x.flat)
    if any(d[:start]+d[stop:]) or energy <= 0:
        raise ValueError("window")
    total = sum((u+v)**2-u**2 for u, v in zip(e, d))
    running = inner = 0
    for i in range(start, stop-1):
        running += d[i]
        inner += 2*running*(e[i]-e[i+1])
    terminal = 2*(running+d[stop-1])*e[stop-1]
    square = sum(v*v for v in d)
    if total != inner+terminal+square:
        raise ValueError("identity")
    return dict(exact=str(total/energy), inner=float(inner/energy), terminal=float(terminal/energy),
                square=float(square/energy), changed=sum(bool(v) for v in d), worse=total > 0)


def evaluate(base, stream, candidate, pin, dry_run):
    programs = [base, stream, Path(str(stream)+"san"), candidate, Path(str(candidate)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
        "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
        "9f703cea97aa9933dac64ff100a7e6f58853ac2e501cc93e6bb9cac8b1b7fe47",
        "b0c7e0f3ccbf7e2f609b503075df7e94939a0ae9ebf953e627c8bf4c5b929bed",
        "113030e47f61a1165a4433e1bd4ec5166a62e8898330601e1a61c01d0da36a57",
        "3e7c911d2b36d8f433a2ed1e1d4861728a011f3c35cd5b20bb32832cdbb60ab6"
]:
        raise ValueError("program drift")
    witnesses = read(396, pin)["witnesses"]
    full = read(390, "b09347954dbc8a0953661317b7e814abc0c06042fa167683059af48b0559f5c0")["levels"]
    extra = read(392, "8f95d8916c28b65951fa39d16616731284bfe8dd7489ff90c22c3fdaf939c7c1")["rows"]
    new = {(r["percent"], tuple(r["key"])): r for r in extra if r["target"]}
    selected = [dict(r, percent=int(p)) for p, level in full.items() for r in level["rows"]
                if r["single"]["original"] < 0 or r["double"]["original"] < 0]
    if len(selected) != 12 or len(new) != 4 or len(witnesses) != 5:
        raise ValueError("coverage")
    if dry_run:
        return dict(targets=len(selected))
    rows = []
    for row, clean, mix, x in inputs(selected):
        k, level = row["key"], row["percent"]
        single = row["single"]["original"] < 0
        name, arm, start, stop = ("single", 2, 448, 640) if single else ("double", 4, 0, 767)
        end = 200+k[2]
        extra_row = new.pop((level, tuple(k)), None)
        pair = programs[3:] if extra_row else programs[1:3]

        def render(data, tag):
            a, b, san = [subprocess.run([p, str(k[2])], input=data, capture_output=True,
                                        check=True, timeout=15) for p in [base, *pair]]
            if a.stderr or b.stdout != san.stdout or b.stderr != san.stderr:
                raise ValueError("sanitizer")
            if not extra_row and (b.stderr or digest(b.stdout) != row[tag+"_output"]):
                raise ValueError("output")
            y, z = [np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160).astype(float) for p in (a, b)]
            if not np.isfinite([y, z]).all() or not np.array_equal(y[[0, 1, 3]], z[[0, 1, 3]]):
                raise ValueError("controls")
            idx = np.flatnonzero(y[arm] != z[arm])-end*160
            if not len(idx) or min(idx) < start or max(idx) >= stop:
                raise ValueError("support")
            return y, z

        a, b = render(clean, "clean")
        u, v = render(mix, "mix")
        ref = row[name]
        expected = extra_row or ref
        scores = [deviation(y[0], y[arm-1], y[arm], slice(end, end+50))["delta_db"] for y in (a, b)]
        w = slice(end, end+5)
        before, after = u[arm, w]-a[arm, w], v[arm, w]-b[arm, w]
        weak = paired(after, x)["error"] - paired(before, x)["error"]
        prior = extra_row["weak_delta"] if extra_row else ref["weak"]["error"]-ref["baseline"]["error"]
        if (scores != [expected["base"], expected["candidate"]] or weak != prior
                or paired(before, x) != ref["baseline"]):
            raise ValueError("historical score")
        parts = split_error(before, after, x, start, stop)
        rows.append(dict(key=k, percent=level, branch=name, weak=weak, **parts))
    if new or sorted((r["percent"], r["key"]) for r in rows if r["weak"] > 0) != sorted(
            (int(r["level"]), r["key"]) for r in witnesses):
        raise ValueError("conflicts")
    return dict(rows=rows, sign_matches=all(r["worse"] == (r["weak"] > 0) for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "stream", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
