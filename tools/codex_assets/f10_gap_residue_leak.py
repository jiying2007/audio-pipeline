"""Bounded first-order feedback sweep on frozen correction windows."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_second_order import deviation, digest, feedback, inputs, paired, read, split_error


def leak(signal, step, k):
    residual = 0.
    output = np.empty_like(signal)
    for i, value in enumerate(signal-step):
        total = value + residual*(k/16)
        output[i] = np.float32(total)
        residual = total-output[i]
    return output


def evaluate(base, stream, candidate, pin, dry_run):
    if [digest(p.read_bytes()) for p in (base, stream, candidate)] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9f703cea97aa9933dac64ff100a7e6f58853ac2e501cc93e6bb9cac8b1b7fe47",
            "113030e47f61a1165a4433e1bd4ec5166a62e8898330601e1a61c01d0da36a57"]:
        raise ValueError("program drift")
    results = read(398, pin)["rows"]
    prior = read(397, "8f1d93520c87d4673eada7265e827e75347cad325ac03b4d85a2eb2510ee940b")["rows"]
    added = {(r["percent"], tuple(r["key"])) for r in read(392, "8f95d8916c28b65951fa39d16616731284bfe8dd7489ff90c22c3fdaf939c7c1")["rows"]
             if r["target"]}
    if len(results) != 12 or len(prior) != 12 or len(added) != 4:
        raise ValueError("coverage")
    if dry_run:
        return dict(targets=12, coefficients=17)
    runs = [[] for _ in range(17)]
    for check, (row, clean, mix, x) in zip(results, inputs(prior)):
        key, level = row["key"], row["percent"]
        if (key, level) != (check["key"], check["percent"]):
            raise ValueError("order")
        n = key[2]
        arm, start, stop = (2, 448, 640) if row["branch"] == "single" else (4, 0, 767)
        end = 200+n
        w, span = slice(end, end+5), slice(start, stop)
        exe = candidate if (level, tuple(key)) in added else stream

        def render(data):
            a, b = [subprocess.run([p, str(n)], input=data, check=True,
                                    capture_output=True, timeout=15) for p in (base, exe)]
            if a.stderr or (exe == stream and b.stderr):
                raise ValueError("diagnostic")
            y, z = [np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160).astype(float) for p in (a, b)]
            source = y[arm, w].ravel()[span]
            expected = z[arm, w].ravel()[span]
            step = np.ldexp(np.rint(np.ldexp(source-expected, 23)), -23)
            options = [leak(source, step, k) for k in range(17)]
            if (not np.array_equal(options[0], (source-step).astype("=f4"))
                    or not np.array_equal(options[-1], expected)):
                raise ValueError("endpoint")
            options.append(feedback(source, step, 2))
            return y, options, step

        a, left, lo = render(clean)
        u, right, hi = render(mix)
        if not np.array_equal(lo, hi):
            raise ValueError("grid mismatch")
        before = u[arm, w]-a[arm, w]
        score = paired(before, x)["error"]
        db = deviation(a[0], a[arm-1], a[arm], slice(end, end+50))["delta_db"]
        for k, (l, r) in enumerate(zip(left, right)):
            c, z = a[arm].copy(), u[arm, w].copy()
            c[w].ravel()[span], z.ravel()[span] = l, r
            after = z-c[w]
            exact = split_error(before, after, x, start, stop)
            if k == 17:
                if exact["exact"] != check["exact"]:
                    raise ValueError("second order")
                continue
            if k == 16 and exact["exact"] != row["exact"]:
                raise ValueError("first order")
            bound = np.spacing(np.abs(np.stack((z, c[w]))).astype("=f4")).astype(float).sum(0)
            change = deviation(a[0], a[arm-1], c, slice(end, end+50))["delta_db"]-db
            weak = paired(after, x)["error"]-score
            beyond = int((np.abs(after-before) > bound).sum())
            runs[k].append(dict(key=key, percent=level, branch=row["branch"], recovery=change,
                                weak=weak, beyond=beyond, exact=exact["exact"],
                                sign_match=exact["worse"] == (weak > 0),
                                safe=bool(change < 0 and weak <= 0 and not beyond)))
    summary = []
    for k, rows in enumerate(runs):
        counts = {name: sum(r["safe"] for r in rows if r["branch"] == name)
                  for name in ("single", "double")}
        summary.append(dict(k=k, weak=sum(r["weak"] > 0 for r in rows),
                            beyond=sum(r["beyond"] for r in rows), **counts))
    return dict(summary=summary, runs=runs)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "stream", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
