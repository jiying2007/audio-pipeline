"""FE-F10-167. Test one estimator change against frozen FE-F10-163."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_motion_background import window
from f10_motion_timing import evidence, passed, setups, trial


def evaluate(parent, candidate, dry_run):
    frozen = evidence("163.results", "3359d009a3ab3c9902b2237f324e9ee50ffae2414fb765916197edd404629ed2")
    old = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    controls = evidence("166.results", "e53e6181c2ea62b6df39e084f7a1ac9e52f6c1f45544fb0a7374e4d57d04a04c")["development"]["controls"]
    scores = frozen["development"]["rows"]
    programs = [[p, Path(str(p)+"san")] for p in (parent, candidate)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs[0]] != [
            s.split()[0] for s in frozen["binary_sha256"].splitlines()]:
        raise ValueError("parent identity")
    if len(old) != 512 or len(scores) != 512 or len(controls) != 16:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(old), controls=len(controls))
    setup = setups(programs)
    new = {}
    for key, expected in controls.items():
        k, h, lead = map(int, key.split("/"))
        _, _, _, noise, refs, _ = setup[k, lead]
        if not np.array_equal(refs[0][:, 160], refs[1][:, 160]):
            raise ValueError("background decision")
        baseline, new[key] = [[window(ref, noise, h+i) for i in (-50, 100)] for ref in refs]
        if baseline != expected:
            raise ValueError("background drift")
    # Reuse the timing harness with the frozen FE-F10-163 control scores.
    rows = [dict(r, scores=[None, s]) for r, s in zip(old, scores)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        out = list(pool.map(lambda r: trial(r, setup, programs), rows))
    a, b = (np.array([passed(s) for s in arm]) for arm in (scores, out))
    gains, losses = (~a & b).sum(0), (a & ~b).sum(0)
    c, d = (np.array([[w["db"] for w in arm[key]] for key in controls]) >= 3
            for arm in (controls, new))
    recovered = [key for key, hit in zip(controls, (~c & d)[:, 1, 0])
                 if key.endswith("/0") and hit]
    return dict(met=bool(not losses.any() and not (c & ~d).any() and recovered and gains[3]),
                order="127.development.rows", baseline=a.sum(0).tolist(), counts=b.sum(0).tolist(),
                gains=gains.tolist(), losses=losses.tolist(), recovered=recovered,
                control_losses=(c & ~d).sum(0).tolist(), controls=new, rows=out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
