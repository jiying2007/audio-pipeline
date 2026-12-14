"""FE-F10-236. Bound binary32 error of scaling and subtracting a frozen correction."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_gain_certificate import (IDS, RATE, REFERENCE, cases, coefficients,
                                  replay, signals, units)


def exact_stats(raw, mix, x, row):
    if coefficients(raw, mix, x) != {k: list(map(int, row[k])) for k in ("a", "b")}:
        raise ValueError("coefficient drift")
    a = list(map(int, row["a"]))
    b = list(map(int, row["b"]))
    if min(a) <= 0 or min(b) < 0:
        raise ValueError("sign")
    scale = 1 << 24
    errors = []
    remainder = 0
    for u, v, w in zip(raw, mix, x):
        residuals = []
        for e, d, f, g, target in zip(units(u[0]), units(u[1]), units(v[0]), units(v[1]), units(w)):
            r, q = f-e-target, g-d
            residuals.append(r)
            # Values are in 2^-149 units. Each rounded operation adds at most
            # 2^-24 times its input magnitude plus half a unit.
            rho = abs(e)+abs(f)+3*(abs(d)+abs(g))+3*scale
            remainder += 2*(abs(r)+abs(q))*rho
        errors.append(sum(value*value for value in residuals))
    threshold = Fraction(remainder, scale*min(a))
    lower = (min(a)*scale-100*remainder)
    checks = []
    for vector in ([np.full(5, t, dtype="=f4") for t in (0, 2.**-149, .01, .5, 1)]
                   + list(np.eye(5, dtype="=f4"))):
        y = [t[:, 0]-vector[:, None]*t[:, 1] for t in (raw, mix)]
        measured = -sum(errors)
        ideal = Fraction(0)
        for j, (u, v, w) in enumerate(zip(*y, x)):
            measured += sum((f-e-target)**2 for e, f, target in zip(units(u), units(v), units(w)))
            gain = Fraction(float(vector[j]))
            ideal += a[j]*gain+b[j]*gain*gain
        if measured*scale < ideal*scale-remainder:
            raise ValueError("bound violated")
        checks.append(str(measured))
    return dict(met=lower > 0, remainder=str(remainder), cutoff=float(threshold),
                lower_numerator=str(lower), checks=checks)


def evaluate(probe, dry_run):
    programs = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["f37e8207cf38fe454fb4cae28020d70d1198d2ecfc1c7d4528490491a6d967c7","6da59a0b74d044a05dbf4f874dedffcf0c6f4b4d4406f7d3804a2f77b8c8a801"]:
        raise ValueError("probe drift")
    if units([0, -1, 1, 2.**-149]) != [0, -(1 << 149), 1 << 149, 1]:
        raise ValueError("binary units")
    def pinned(n, digest):
        buf = REFERENCE.with_name(f"FE_F10_{n}.results.json").read_bytes()
        if hashlib.sha256(buf).hexdigest() != digest:
            raise ValueError("evidence drift")
        return json.loads(buf)["development"]
    prior = pinned(234, "57cb7c086e401ef4643c6b47c7f374e3a2d383e1693dd2a24e68df638289b0ad")["rows"]
    frozen = pinned(232, "b3727e9ce1ced83a70b4258b3755ae54e68b0504ea83e2aad002b58a32764a2c")
    recovery = dict(weak=frozen["weak"]["rows"], early=frozen["early"]["rows"])
    data = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())
    keys = {(r["case"], r["channel"], r["frames"]): r["input_sha256"] for r in data["stress"]["rows"]}
    weak = signals("weak")[2][32000:32800].reshape(5, 160)
    x = weak/32768.
    jobs = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            original = np.column_stack((mic[region, ch].reshape(-1, 160),
                                        ref[region].reshape(-1, 160))).astype(np.int16)
            raw = original.tobytes()
            for n in (1, 2, 3):
                key = (case["case"], ch, n)
                if hashlib.sha256(raw).hexdigest() != keys[key]:
                    raise ValueError("original input")
                mix = original.astype(float)
                mix[200+n:205+n, :160] += weak
                old = recovery["weak"][len(jobs)]
                if list(key) != old["key"] or hashlib.sha256(mix.astype(np.int16).tobytes()).hexdigest() != old["mix"]:
                    raise ValueError("recovery input drift")
                times = np.arange(32000-160*n, 32000+800)/RATE
                chirp = np.rint(.25*(3000*np.sin(2*np.pi*(211*times+13*times**2))))
                if not np.array_equal(chirp[-800:], weak.ravel()):
                    raise ValueError("phase mismatch")
                mix[200:200+n, :160] += chirp[:-800].reshape(n, 160)
                if hashlib.sha256(mix.astype(np.int16).tobytes()).hexdigest() != recovery["early"][len(jobs)]["mix"]:
                    raise ValueError("early onset input drift")
                pre = np.arange(32000-160*(n+10), 32000-160*n)/RATE
                mix[190:200, :160] += np.rint(750*np.sin(2*np.pi*(211*pre+13*pre**2))).reshape(10, 160)
                if not np.array_equal(mix, mix.astype(np.int16)):
                    raise ValueError("PCM range")
                jobs.append((key, raw, mix.astype(np.int16).tobytes()))
    if len(jobs) != 48:
        raise ValueError("coverage")
    if dry_run:
        return dict(witness=jobs[2][0])

    row = pinned(235, "8943d1fde092a323542166f1d7353aac770f6f6e324e22d188a9db4923625598")["rows"][2]
    key, raw, mix = jobs[2]
    if list(key) != row["key"] or key != (3, 0, 3) or hashlib.sha256(mix).hexdigest() != prior[2]["mix"]:
        raise ValueError("witness identity")
    outputs = []
    for data in (raw, mix):
        u, v = [replay(p, data, 3) for p in programs]
        if u != v:
            raise ValueError("sanitizer")
        arr = np.frombuffer(u, "=f4").reshape(5, 400, 3, 160)
        if not np.isfinite(arr).all() or np.max(np.abs(arr)) >= 2.**120:
            raise ValueError("finite range")
        outputs.append(arr[:, 203:208].copy())
    summary = {label: exact_stats(outputs[0][arm], outputs[1][arm], x, row[label])
               for label, arm in (("single", 2), ("double", 4))}
    return dict(met=all(v["met"] for v in summary.values()), summary=summary)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
