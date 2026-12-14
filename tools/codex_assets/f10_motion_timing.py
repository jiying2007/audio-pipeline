"""FE-F10-163. Locked development-only timing comparison with FE-F10-126."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"tests/research/f10_reference"))
from onset_sweep import RATE, activity, cases, digest, evidence, fixtures, measure, render, variants


def passed(s):
    return [s["delta"] >= -.3, *(v >= 3 for v in s["gap"]+s["end"])]


def setups(programs):
    calibration = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    records = {c["case"]: (folder, raw) for c, folder, raw, _ in cases((5, 13))}
    windows = {(k, t): z for k, t, *z in fixtures()}
    setups_by_case = {}
    for cal in calibration["calibration"]:
        k = cal["case"]
        folder, raw = records[k]
        noise = raw[4*RATE:4*RATE+330*160].astype(float)
        if (len(noise) != 330*160 or digest(raw[3*RATE:4*RATE, 0].astype("<i2")) != cal["sha256"]
                or not all(activity(folder, t).all() for t in range(4, 8))):
            raise ValueError("fixture")
        quiet = windows[k, 4][2]
        for lead in (0, 1):
            bg = noise.copy()
            if lead:
                bg[:RATE] += windows[k, 4][4][:, None]
            refs = [render(arm, quiet, cal, bg)[0] for arm in programs]
            setups_by_case[k, lead] = quiet, cal, bg, noise, refs, windows[k, 5][3:]
    return setups_by_case


def trial(r, setup, programs):
    quiet, cal, bg, noise, refs, voices = setup[r["case"], r["lead"]]
    v = r["scale"]*voices[("original", "mid").index(r["kind"])]
    start = r["hop"]*160
    pair = bg.copy()
    pair[start:start+RATE] += np.column_stack((v, dict(variants(v))[r["mode"]]))
    scores = []
    masks = []
    for arm, ref in zip(programs, refs):
        frames, key = render(arm, quiet, cal, pair)
        if key != r["sha256"] or frames[:r["hop"]-1].tobytes() != ref[:r["hop"]-1].tobytes():
            raise ValueError("identity or future prefix")
        masks.append(frames[:, 160].tobytes())
        scores.append(measure(frames, pair, noise, start, v))
    if masks[0] != masks[1] or scores[0] != r["scores"][1]:
        raise ValueError("decision or score drift")
    return scores[1]


def evaluate(parent, candidate, dry_run):
    frozen = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")
    rows = frozen["development"]["rows"]
    hashes = {Path(path).name: sha for sha, path in
              (s.split() for s in frozen["binary_sha256"].splitlines())}
    programs = [[p, Path(str(p)+"san")] for p in (parent, candidate)]
    for p in programs[0]:
        if hashlib.sha256(p.read_bytes()).hexdigest() != hashes[p.name]:
            raise ValueError("control identity")
    if len(rows) != 512 or len({r["sha256"] for r in rows}) != 512:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(rows))
    setup = setups(programs)
    with ThreadPoolExecutor(max_workers=2) as pool:
        out = list(pool.map(lambda r: trial(r, setup, programs), rows))
    a = np.array([passed(r["scores"][1]) for r in rows])
    b = np.array([passed(s) for s in out])
    gains, losses = (~a & b).sum(0), (a & ~b).sum(0)
    return dict(met=bool(not losses.any() and gains[2]+gains[4] > 0),
                order="127.development.rows", baseline=a.sum(0).tolist(), counts=b.sum(0).tolist(),
                gains=gains.tolist(), losses=losses.tolist(), rows=out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
