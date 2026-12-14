"""FE-F10-350. Exact dyadic audit of common-grid output corrections."""
import argparse
from fractions import Fraction as F
import json
import math
from pathlib import Path

import numpy as np

from f10_single_fma_trace import residual
from f10_window_grid import IDS, RATE, cases, deviation, digest, paired, read, run


def width(x):
    n = abs(x.numerator)
    return n.bit_length() - (n & -n).bit_length() + 1 if n else 0


def exponent(x):
    return abs(x.numerator).bit_length() - x.denominator.bit_length() if x else None


def audit(x, step, y):
    exact = F(float(x))-F(float(step))
    error = residual((np.float32(x), np.float32(1), step, np.float32(y)))
    bits = width(exact)
    if (bits > 24) != bool(error):
        raise ValueError("representability")
    return error, dict(bits=bits, before=exponent(F(float(x))), after=exponent(exact))


def limits(a, b, step):
    units = int(math.ldexp(float(step), 23))
    if not 0 < abs(units) <= 2**24:
        raise ValueError("grid budget")
    best = [-1, -1]
    for start in range(0, abs(units)+1, 65536):
        k = np.arange(start, min(abs(units)+1, start+65536))
        shift = np.ldexp(k.astype(float)*np.sign(units), -23)
        errors = []
        for x in (a, b):
            # Require exact binary64 subtraction throughout the grid interval.
            if max(abs(F(float(x))), abs(F(float(x))-F(float(step)))) * max(
                    F(float(x)).denominator, 2**23) >= 2**53:
                raise ValueError("binary64 bound")
            z = x-shift
            errors.append(z.astype("=f4").astype(float)-z)
        left, right = errors
        for i, mask in enumerate(((left == 0) & (right == 0), left == right)):
            if mask.any():
                best[i] = int(k[mask][-1])
    if not 0 <= best[0] <= best[1] < abs(units):
        raise ValueError("grid bound")
    return dict(units=units, exact=best[0], paired=best[1])


def inputs(rows):
    sources = {case["case"]: (int((case["window_sec"][0]-.5)*RATE), mic, ref)
               for case, _, mic, ref in cases(IDS)}
    levels = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    for row in rows:
        case, ch, n = row["key"]
        level = row["percent"]
        anchor, = [r for r in levels[str(level)]["rows"] if r["key"] == row["key"]]
        start, mic, ref = sources[case]
        w = slice(start, start+64000)
        data = np.column_stack((mic[w, ch].reshape(-1, 160), ref[w].reshape(-1, 160))).astype(float)
        end = 200+n
        data[end, 160:] = np.rint(data[end, 160:]*(level/100))
        clean = data.astype("=i2").tobytes()
        t = np.arange(32000-160*(end-160), 32800)/RATE
        chirp = np.rint(750*np.sin(2*np.pi*(211*t+13*t**2))).reshape(-1, 160)
        data[160:end+5, :160] += chirp
        mix = data.astype("=i2").tobytes()
        if digest(clean) != anchor["clean"] or digest(mix) != anchor["mix"]:
            raise ValueError("input drift")
        yield row, clean, mix, chirp[-5:]/32768.


def evaluate(base, trace, grid, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90"]:
        raise ValueError("program drift")
    try:
        audit(1., np.float32(.5), .6)
    except ValueError:
        pass
    else:
        raise ValueError("bad rounding accepted")
    rows = read(349, pin)["rows"]
    points = []
    total = 0
    for row, clean, mix, x in inputs(rows):
        if dry_run:
            continue
        n = row["key"][2]
        arm = {"single": 2, "double": 4}[row["arm"]]
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        end = 200+n
        scores = [deviation(y[0], y[arm-1], y[arm], slice(end, end+50))["delta_db"]
                  for y in (a, b, g)]
        w = slice(end, end+5)
        old, new = u[arm, w]-a[arm, w], h[arm, w]-g[arm, w]
        if (c != d or scores != row["scores"] or paired(new, x) != row["weak"]
                or paired(new, x)["error"]-paired(old, x)["error"] != row["delta"]
                or np.count_nonzero(new-old) != row["changed"]):
            raise ValueError("replay")
        first = 448 if arm == 2 else 0
        for i, step in enumerate(np.frombuffer(c, "=f4"), first):
            total += 1
            l, r, p, q = [z[arm, w].flat[i] for z in (a, u, g, h)]
            e, left = audit(l, step, p)
            f, right = audit(r, step, q)
            if f-e != F(float((new-old).flat[i])):
                raise ValueError("pair drift")
            if f != e:
                points.append(dict(key=row["key"], percent=row["percent"], offset=i,
                                   clean=left, mixed=right, **limits(l, r, step)))
    if dry_run:
        return dict(pairs=len(rows))
    if total != 3836 or len(points) != 23:
        raise ValueError("coverage")
    met = all(any(z["bits"] > 24 and z["before"] is not None and z["after"] > z["before"]
                  for z in (p["clean"], p["mixed"])) for p in points)
    return dict(met=met, total=total, points=points)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
