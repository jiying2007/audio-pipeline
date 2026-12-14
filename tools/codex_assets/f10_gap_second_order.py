"""Second-order error feedback on frozen development actions."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_exact_error import deviation, digest, inputs, paired, read, split_error


def feedback(signal, correction, order):
    older = previous = 0.
    out = np.empty_like(signal)
    for i, (x, step) in enumerate(zip(signal, correction)):
        value = (x-step) + (previous if order == 1 else 2*previous-older)
        out[i] = np.float32(value)
        older, previous = previous, value-out[i]
    return out


def evaluate(base, stream, candidate, pin, dry_run):
    programs = [base, stream, candidate]
    if [digest(p.read_bytes()) for p in programs] != [
        "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
        "9f703cea97aa9933dac64ff100a7e6f58853ac2e501cc93e6bb9cac8b1b7fe47",
        "113030e47f61a1165a4433e1bd4ec5166a62e8898330601e1a61c01d0da36a57"
]:
        raise ValueError("program drift")
    prior = read(397, pin)["rows"]
    added = {(r["percent"], tuple(r["key"])) for r in read(392, "8f95d8916c28b65951fa39d16616731284bfe8dd7489ff90c22c3fdaf939c7c1")["rows"]
             if r["target"]}
    if len(prior) != 12 or len(added) != 4:
        raise ValueError("coverage")
    if dry_run:
        return dict(targets=len(prior))
    rows = []
    for row, clean, mix, x in inputs(prior):
        key, level = row["key"], row["percent"]
        n = key[2]
        arm, start, stop = (2, 448, 640) if row["branch"] == "single" else (4, 0, 767)
        end = 200+n
        w = slice(end, end+5)
        span = slice(start, stop)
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
            if not np.array_equal(feedback(source, step, 1), expected):
                raise ValueError("replay")
            out = y[arm].copy()
            out[w].ravel()[span] = feedback(source, step, 2)
            if not np.isfinite(out).all():
                raise ValueError("output")
            return y, z[arm, w], out, step

        a, b, c, lo = render(clean)
        u, v, z, hi = render(mix)
        if not np.array_equal(lo, hi):
            raise ValueError("grid mismatch")
        before = u[arm, w]-a[arm, w]
        if split_error(before, v-b, x, start, stop)["exact"] != row["exact"]:
            raise ValueError("anchor")
        scores = [deviation(a[0], a[arm-1], y, slice(end, end+50))["delta_db"] for y in (a[arm], c)]
        after = z[w]-c[w]
        bound = np.spacing(np.abs(np.stack((z[w], c[w]))).astype("=f4")).astype(float).sum(0)
        delta = paired(after, x)["error"]-paired(before, x)["error"]
        rows.append(dict(key=key, percent=level, recovery=scores[1]-scores[0], weak=delta,
                         beyond=int((np.abs(after-before) > bound).sum()),
                         **split_error(before, after, x, start, stop)))
    return dict(rows=rows, met=all(r["recovery"] < 0 and r["weak"] <= 0 and not r["beyond"]
                                   for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "stream", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
