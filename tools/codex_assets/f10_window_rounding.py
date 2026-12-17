"""FE-F10-348. Audit the signed perturbation pairs without changing the DSP."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_single_fma_trace import residual
from f10_window_gain_pairs import IDS, RATE, cases, deviation, digest, paired, read


def rounding(record, repeated):
    e, gain, delta, y = record
    if repeated:
        product = gain * delta
        residual((np.float32(0), gain, delta, -product))
        return residual((e, product, np.float32(1), y))
    return residual(record)


def render(programs, buf, n, arm):
    base, raw, trace, san = [
        subprocess.run([p, str(n)], input=buf, capture_output=True, timeout=15, check=True)
        for p in programs]
    if (base.stderr or raw.stderr or raw.stdout != trace.stdout or raw.stdout != san.stdout
            or trace.stderr != san.stderr):
        raise ValueError("instrumentation")
    a, b = [np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160) for p in (base, raw)]
    records = np.frombuffer(trace.stderr, "=f4").reshape(-1, 6)
    offsets = np.arange(448, 640) if arm == 2 else np.arange(767)
    idx = (200+n)*160 + offsets
    expected = a.copy()
    expected[arm].reshape(-1)[idx] = records[:, 5]
    if (not all(np.isfinite(z).all() for z in (a, b, records))
            or not np.all(records[:, 0] == arm) or not np.array_equal(records[:, 1], offsets)
            or a[arm].ravel()[idx].tobytes() != records[:, 2].tobytes()
            or expected.tobytes() != b.tobytes()):
        raise ValueError("control or sample drift")
    errors = [Fraction(0)] * 800
    for i, r in zip(offsets, records):
        errors[i] = rounding(r[2:], arm == 4)
    return a.astype(float), b.astype(float), records[:, 3:5].tobytes(), errors


def evaluate(base, window, probe, pin, dry_run):
    programs = [base, window, probe, Path(str(probe)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "0415b3614cc6ff9e6b1e7791c9014de4651aef807e50e158b44538252f0a6f1a",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "440a19dc82b22151a5fb23417b90492df46e3996df229c574b09d6847211d3c6"]:
        raise ValueError("program drift")
    for repeated in (True, False):
        try:
            rounding(np.array([1, .5, 1, .6], dtype="=f4"), repeated)
        except ValueError:
            continue
        raise ValueError("bad rounding accepted")
    levels = read(347, pin)["levels"]
    sources = {case["case"]: (int((case["window_sec"][0]-.5)*RATE), mic, ref)
               for case, _, mic, ref in cases(IDS)}
    rows = []
    for percent in (99, 101):
        for row in levels[str(percent)]["rows"]:
            for name, arm in (("single", 2), ("double", 4)):
                prior = row[name]
                if prior["candidate"] >= prior["base"]:
                    continue
                case, ch, n = row["key"]
                start, mic, ref = sources[case]
                w = slice(start, start+64000)
                data = np.column_stack((mic[w, ch].reshape(-1, 160),
                                        ref[w].reshape(-1, 160))).astype("=i2")
                end = 200+n
                data[end, 160:] = np.rint(data[end, 160:]*(percent/100))
                clean = data.tobytes()
                t = np.arange(32000-160*(end-160), 32800)/RATE
                chirp = np.rint(750*np.sin(2*np.pi*(211*t+13*t**2))).reshape(-1, 160)
                data[160:end+5, :160] += chirp.astype("=i2")
                mix = data.tobytes()
                if digest(clean) != row["clean"] or digest(mix) != row["mix"]:
                    raise ValueError("input drift")
                result = dict(percent=percent, key=row["key"], arm=name)
                rows.append(result)
                if dry_run:
                    continue
                a, b, c, e = render(programs, clean, n, arm)
                u, v, d, f = render(programs, mix, n, arm)
                if c != d or any(y[:, :160].tobytes() != z[:, :160].tobytes()
                                 for y, z in ((a, u), (b, v))):
                    raise ValueError("correction or prefix drift")
                w = slice(end, end+5)
                before, after = u[arm, w]-a[arm, w], v[arm, w]-b[arm, w]
                diff = after-before
                if any(Fraction(float(z)) != m-r for z, m, r in zip(diff.ravel(), f, e)):
                    raise ValueError("unexplained difference")
                x = chirp[-5:]/32768.
                p, q = paired(before, x), paired(after, x)
                scores = [deviation(y[0], y[arm-1], y[arm], slice(end, end+50))["delta_db"]
                          for y in (a, b)]
                if (p != prior["baseline"] or q != prior["weak"]
                        or scores != [prior["base"], prior["candidate"]]):
                    raise ValueError("metric drift")
                delta = q["error"]-p["error"]
                frames = (diff*(after+before-2*x)).sum(axis=1)/np.sum(x*x)
                if not abs(frames.sum()-delta) <= 1e-14:
                    raise ValueError("frame attribution")
                result.update(delta=delta, frames=frames.tolist(), changed=int(np.count_nonzero(diff)),
                              peak=int(np.argmax(np.abs(diff))))
    if len(rows) != 8 or (not dry_run and sum(r["delta"] > 0 for r in rows) != 6):
        raise ValueError("coverage")
    return dict(rows=rows, dry_run=dry_run)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "window", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
