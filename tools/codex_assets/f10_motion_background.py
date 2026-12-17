"""FE-F10-166. Matched development backgrounds for the locked timing study."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_motion_timing import RATE, evidence, measure, passed, render, setups, variants
from onset_sweep import bands


def window(frames, noise, hop):
    w = frames[hop:hop+50]
    x = noise[hop*160:(hop+50)*160, 0]
    if len(w) != 50:
        raise ValueError("short window")
    db = 10*np.log10(bands(x)/bands(w[:, :160].astype(float).ravel()))
    return dict(db=db.tolist(), mask=np.bincount(w[:, 160].astype(int), minlength=3).tolist())


def replay(program, setup, item):
    r, expected = item
    quiet, cal, bg, noise, refs, voices = setup[r["case"], r["lead"]]
    v = r["scale"]*voices[("original", "mid").index(r["kind"])]
    start = r["hop"]*160
    pair = bg.copy()
    pair[start:start+RATE] += np.column_stack((v, dict(variants(v))[r["mode"]]))
    frames, key = render(program, quiet, cal, pair)
    if key != r["sha256"] or frames[:r["hop"]-1].tobytes() != refs[0][:r["hop"]-1].tobytes():
        raise ValueError("identity or future prefix")
    if measure(frames, pair, noise, start, v) != expected:
        raise ValueError("score drift")
    return [window(frames, noise, r["hop"]+offset) for offset in (-50, 100)]


def evaluate(exe, dry_run):
    rows = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    lock = evidence("163.results", "3359d009a3ab3c9902b2237f324e9ee50ffae2414fb765916197edd404629ed2")
    scores = lock["development"]["rows"]
    program = [exe, Path(str(exe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in program] != [
            s.split()[0] for s in lock["binary_sha256"].splitlines()]:
        raise ValueError("binary identity")
    if len(rows) != len(scores) or len(rows) != 512 or len({r["sha256"] for r in rows}) != 512:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(rows))
    setup = setups([program])
    controls = {}
    for r in rows:
        k, h = r["case"], r["hop"]
        for lead in (0, 1):
            key = f"{k}/{h}/{lead}"
            if key not in controls:
                _, _, _, noise, refs, _ = setup[k, lead]
                controls[key] = [window(refs[0], noise, h+offset) for offset in (-50, 100)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        mixed = list(pool.map(lambda item: replay(program, setup, item), zip(rows, scores)))
    patterns = [Counter(), Counter()]
    for r, m in zip(rows, mixed):
        prefix = f"{r['case']}/{r['hop']}/"
        arms = (controls[prefix+"0"], controls[prefix+str(r["lead"])], m)
        for i, counts in enumerate(patterns):
            counts["".join(str(int(a[i]["db"][0] >= 3)) for a in arms)] += 1
    failed = sum(n for code, n in patterns[1].items() if code.endswith("0"))
    inherited = sum(n for code, n in patterns[1].items() if code[0] == code[2] == "0")
    return dict(met=2*inherited > failed, inherited=inherited, failed=failed,
                counts=np.array([passed(s) for s in scores]).sum(0).tolist(),
                patterns=patterns, controls=controls, order="127.development.rows", mixed=mixed)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("exe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
