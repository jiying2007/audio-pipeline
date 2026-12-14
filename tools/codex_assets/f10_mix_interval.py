"""FE-F10-200. Exact output-space projection and paired-error constraints."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import json
from pathlib import Path

import numpy as np

from f10_quantum_extension import CASES, errors, evidence, measure, packed, pinned, run, signals, wave
from f10_jump_polarity import split


def integers(a):
    # All input samples are binary32 or exact S16/32768.
    m, exp = np.frexp(a.astype(float))
    mantissa = (m*(1 << 24)).astype(np.int64)
    shift = exp.astype(int)+125
    if np.any(shift < 0):
        # Subnormals have trailing zeros in the normalized significand.
        mantissa = mantissa >> np.maximum(-shift, 0)
    return mantissa.astype(object) << np.maximum(shift, 0).astype(object)


def cap(linear, square):
    if square == 0:
        if linear:
            raise ValueError("impossible derivative")
        return Fraction(1)
    return min(Fraction(1), max(Fraction(0), Fraction(-linear, square)))


def projection(x, normal, old, new):
    energy = sum(x*x)
    deficit = 3*energy-100*sum(x*(old-normal))
    slope = 100*sum(x*(new-old))
    if not energy or slope < deficit:
        raise ValueError("silent or failed endpoint")
    return Fraction(deficit, slope) if deficit > 0 else Fraction(0)


def ratio(q):
    return dict(exact=str(q), value=float(q))


def check():
    u = np.array([1, -1, np.nextafter(np.float32(0), np.float32(1))], dtype=np.float32)
    if integers(u).tolist() != [1 << 149, -(1 << 149), 1]:
        raise ValueError("grid conversion")
    x = np.array([100], dtype=object)
    if (projection(x, x*0, x*0, x) != Fraction(3, 100) or cap(-1, 2) != Fraction(1, 2)
            or cap(0, 0) != 1 or cap(2, 3) != 0):
        raise ValueError("interval direction")


def analyze(paths, item):
    hz, delay, gain = CASES[item["case"]]
    _, ref, zero = signals("jump")
    mic = np.rint(gain*ref)
    mic[32000:] = mic[32000-delay:-delay].copy()
    x = wave(hz)[2]
    def replay(target, scores):
        data = packed(mic+target, ref)
        a, b = [run(path, item["profile"], data)["audio"] for path in paths]
        out = [a[:, 0], a[:, 3], b[:, 3]]
        if [measure(v, target, 0, 1) for v in out] != scores:
            raise ValueError("endpoint scores")
        return np.array(out, dtype=float)
    echo = replay(zero, item["echo"])
    p, n = [replay(sign*x, r["scores"]) for sign, r in zip((1, -1), item["rows"])]
    if not item["echo_ok"]:
        raise ValueError("echo endpoint")
    rows, windows = [], []
    for y, r in zip((p, n), item["rows"]):
        paired = [measure(v, r["sign"]*x, 0, 1) for v in (y-echo)[1:]]
        if errors(paired[1], paired[0]) != r["paired"] or max(r["mixed"]) > 0:
            raise ValueError("paired or mixed drift")
        rows.append(dict(sign=r["sign"], before=r["before"], bounds=[]))
    for start, stop in ((200, 210), (300, 399)):
        t = x[start*160:stop*160]/32768
        a, b, e = [v[:, start+1:stop+1].reshape(3, -1) for v in (p, n, echo)]
        parity = [split(a[i], b[i], e[i], t) for i in (1, 2)]
        windows.append(dict(parity_delta=(parity[1]-parity[0]).tolist(),
                            echo_changed=int(np.sum(np.any((e[2]!=e[1]).reshape(-1, 160), axis=1)))))
        ei = integers(e)
        ti = integers(t)
        for y, row in zip((a, b), rows):
            sign = row["sign"]
            normal, old, new = integers(y)
            residual = old-ei[1]-sign*ti
            step = new-old-(ei[2]-ei[1])
            lin = (2*residual*step).reshape(-1, 160).sum(axis=1)
            sq = (step*step).reshape(-1, 160).sum(axis=1)
            l, q = sum(lin), sum(sq)
            upper = cap(l, q)
            info = dict(linear=str(l), square=str(q), upper=ratio(upper))
            if upper == 0 and item["case"]:
                energy = sum(ti*ti)
                info["terms"] = [[v/energy, w/energy] for v, w in zip(lin, sq)]
                swap = old-ei[2]-sign*ti
                info["echo_only_delta"] = (sum(swap*swap)-sum(residual*residual))/energy
            row["bounds"].append(info)
            if start == 300:
                lower = projection(sign*ti, normal, old, new)
                if bool(lower) == row["before"]:
                    raise ValueError("unexpected projection classification")
                row["lower"] = ratio(lower)
    return dict(backend=item["backend"], profile=item["profile"], case=item["case"],
                windows=windows, rows=rows)


def evaluate(parent, root, san, dry_run):
    check()
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, evidence("197.results", "ad8e79808a76b6a87c36450c97fb25454a8ab84bcd4c70e33734a72772f9f496"))
    data = evidence("199.results", "5fb559cc85572735fb8d71806cf16cf6be2de47ec69a47ac043ab65a4d4fe0e9")["development"]
    jobs = data["results"]
    if len(jobs) != 28 or data["cases"] != list(map(list, CASES)):
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(jobs))
    def execute(item):
        path = Path(item["backend"].lower()+("san" if san else ""))/"f10_stream"
        return analyze([parent/path, root/path], item)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(execute, jobs))
    anchors = [Fraction(r["lower"]["exact"]) for v in results if not v["case"] for r in v["rows"]]
    views = [r for v in results if v["case"] for r in v["rows"]]
    recovered = [Fraction(r["lower"]["exact"]) for r in views if not r["before"]]
    limits = [min(Fraction(b["upper"]["exact"]) for b in r["bounds"]) for r in views]
    if len(views) != 48 or sum(v < 1 for v in limits) != 39 or len(recovered) != 10:
        raise ValueError("regression drift")
    minimum = max(max(anchors), min(recovered))
    return dict(met=max(anchors)>min(limits), anchor=ratio(max(anchors)),
                minimum=ratio(minimum), full=ratio(max(max(anchors), max(recovered))),
                upper=ratio(min(limits)), zero_views=limits.count(0), results=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
