"""FE-F10-206. Synthetic carriers with a shared continuous amplitude envelope."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_envelope import compare, envelope, evidence, measure, outputs, pinned, replay, score


def carriers():
    t = np.arange(32000, 64000)/16000
    phase = 2*np.pi*(211*t+13*t*t)
    raw = np.random.RandomState(206).standard_normal(len(t))
    spectrum = np.fft.rfft(raw)
    f = np.fft.rfftfreq(len(t), 1/16000)
    spectrum[(f < 2000) | (f > 6000)] = 0
    sources = dict(harmonic=sum(np.sin(k*phase)/k for k in range(1, 25)),
                   high=sum(np.sin(k*phase) for k in range(10, 21)),
                   band=np.fft.irfft(spectrum), wide=raw)
    mod = (1+np.cos(2*np.pi*np.arange(len(t))/4000))/2
    result = {"cos": envelope("cos")}
    for name, v in sources.items():
        samples = np.rint(750*v/np.max(abs(v)))
        result[name] = np.pad(np.rint(samples*mod), (32000, 0))
    if any(not np.any(v[48000:63840]) or np.max(abs(v))>750 or np.any(v[:32000])
           for v in result.values()):
        raise ValueError("carrier alignment")
    return result


def group(paths, key, fixed, targets):
    backend, profile = key
    zero = np.zeros(64000)
    control = replay(paths, profile, zero)
    e = outputs(control)
    pure = [measure(v, zero, 0, 1) for v in e]
    safe = compare("echo", pure[0], pure[2]) and all(
        pure[2][w]["power"] <= pure[1][w]["power"] for w in ("onset", "late"))
    rows = []
    for name, x in targets.items():
        for sign in (1, -1):
            pair = replay(paths, profile, sign*x)
            row = score(pair, control, sign*x)
            if name == "cos" and row["scores"] != fixed[backend, profile, sign]:
                raise ValueError("cosine anchor")
            added = np.flatnonzero(pair[1]["active"] > pair[0]["active"])
            rows.append(dict(backend=backend, profile=profile, case=name, sign=sign,
                             added=added.tolist(), **row))
    return dict(safe=bool(safe), pure=pure, rows=rows,
                changed_echo=np.flatnonzero(np.any(e[1]!=e[2], axis=1)).tolist())


def evaluate(parent, root, san, dry_run):
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, evidence("201.results", "d98ee5bcd8df25e78da933daa306c53309db87a4c3ae37b9a1e0e54b3f638724"))
    data = evidence("205.results", "53d7e5b2e12c43bbab35b1b71f75afe4b3e82dd8be4fc58e9c1caad4a0e0a951")
    fixed = {(r["backend"], r["profile"], r["sign"]): r["scores"]
             for g in data["development"]["groups"] for r in g["rows"] if r["case"] == "cos"}
    targets = carriers()
    if len(fixed) != 8:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(fixed)*len(targets))
    def execute(key):
        path = Path(key[0].lower()+("san" if san else ""))/"f10_stream"
        return group([parent/path, root/path], key, fixed, targets)
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups = list(pool.map(execute, [(b, p) for b in ("MDF", "NLMS")
                                         for p in ("call", "assistant")]))
    failed = [i for i, r in enumerate(r for g in groups for r in g["rows"])
              if r["case"] != "cos" and r["paired"][1] > 0 and r["mixed"][1] <= 0]
    return dict(met=bool(failed), failures=failed, groups=groups)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
