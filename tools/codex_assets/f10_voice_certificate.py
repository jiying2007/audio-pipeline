"""FE-F10-155. Outward integer bound for the fixed normal-output power cap."""
import argparse
import json
from math import isqrt
from pathlib import Path

import numpy as np

from f10_gap_paths import digest
from f10_voice_ceiling import compare, evidence, measure, packed, run, signals, wave

UPPER, SCALE = 1035143, 1000000


def integer_sample(v):
    num, den = float(v).as_integer_ratio()
    if (1 << 149) % den:
        raise ValueError("not on binary32 grid")
    return num * ((1 << 149)//den)


def certificate(target, normal):
    if target.shape != normal.shape:
        raise ValueError("shape")
    cross = bound = energy = 0
    for x, y in zip(target, normal):
        a = [int(v) << 134 for v in x]
        b = [integer_sample(v) for v in y]
        xx = sum(v*v for v in a)
        p = xx * sum(v*v for v in b)
        bound += 1+isqrt(p-1) if p else 0
        cross += sum(i*j for i, j in zip(a, b))
        energy += xx
    if not energy:
        raise ValueError("silent target")
    num, den = UPPER*bound-SCALE*cross, SCALE*energy
    return dict(numerator=str(num), denominator=str(den), upper=num/den,
                excluded=100*num < 3*den)


def check():
    if UPPER**200 <= 1000*SCALE**200:
        raise ValueError("rounding direction")
    x = np.array([[1, -1]])
    if certificate(x, x/32768)["excluded"] or not certificate(x, x*0)["excluded"]:
        raise ValueError("unit direction or zero output")
    if integer_sample(np.nextafter(np.float32(0), np.float32(1))) != 1:
        raise ValueError("subnormal")
    try:
        certificate(x*0, x)
    except ValueError:
        return
    raise ValueError("zero energy accepted")


def evaluate(root, san, dry_run):
    check()
    prior = evidence("152.results", "5e962e6613dd30782a8717fde6dae70537cede43ba3f122b1843ecc9033bb0bb")
    locked = evidence("154.results", "7ef646623e9c446509fd68c8b3f062247c97cba30226881877bae8b657e9089b")
    binaries = {Path(p).parent.name: sha for sha, p in
                (line.split() for line in locked["driver_hashes"].splitlines())
                if p.endswith("/f10_stream")}
    for backend in ("mdf", "nlms"):
        key = backend+("san" if san else "")
        if digest((root/key/"f10_stream").read_bytes()) != binaries[key]:
            raise ValueError("binary drift")
    def identity(r):
        return r["backend"], r["profile"], r["hz"]
    controls = {identity(r): r for r in prior["development"]["rows"]}
    if dry_run:
        return dict(views=len(controls))
    rows = []
    for r in locked["development"]["rows"]:
        if r["hz"] is None:
            continue
        backend, profile, hz = identity(r)
        original = controls.pop(identity(r))
        mic, ref, x = wave(hz) if hz else signals("echo")
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        y = run(exe, profile, packed(mic, ref))["audio"]
        normal, out = [measure(y[:, i], x, 0, 1) for i in (0, 3)]
        if normal != original["normal"] or out != r["out"] or compare(r["scene"], normal, out) != r["met"]:
            raise ValueError("score drift")
        proof = certificate(x[48000:63840].reshape(99, 160), y[301:, 0]) if hz else None
        rows.append(dict(backend=backend, profile=profile, hz=hz, passed=r["met"], proof=proof))
    failed = {identity(r) for r in rows if not r["passed"]}
    excluded = {identity(r) for r in rows if r["proof"] and r["proof"]["excluded"]}
    return dict(met=not controls and len(rows) == 24 and len(excluded) == 12 and failed == excluded,
                excluded=len(excluded), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
