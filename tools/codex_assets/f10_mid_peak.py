"""FE-F10-170. Inspect spatial evidence at the frames affected by the cap."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_motion_background import window
from f10_motion_timing import RATE, evidence, measure, setups, variants


def replay(programs, quiet, cal, pair):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    payload = b"".join(bytes([1])+h.tobytes() for h in hops)
    data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()+payload
    outputs = []
    for exe in programs:
        result = subprocess.run([exe], input=data, check=True, capture_output=True, timeout=30)
        if result.stderr:
            raise ValueError("stderr")
        outputs.append(result.stdout)
    rows = np.frombuffer(outputs[2], dtype=[("info", "=f8", 5), ("frame", "=f4", 161)])
    if (len(rows) != 331 or outputs[0] != outputs[1] or outputs[2] != outputs[3]
            or rows["frame"].tobytes() != outputs[0] or not np.isfinite(rows["info"]).all()):
        raise ValueError("probe mismatch")
    p, before, after, peak, sign = rows["info"].T
    if ((p < 0).any() or (before > 1).any() or (after < .5).any() or (before < after).any()
            or (np.abs(peak) > 1.000001).any() or not np.isin(sign, [-1, 0, 1]).all()):
        raise ValueError("trace fields")
    return rows, hashlib.sha256(payload).hexdigest()


def region(rows, start, length):
    subset = rows[start:start+length+1]
    p, before, after, peak, sign = subset["info"].T
    weight = p*(before-after)**2*(subset["frame"][:, 160] == 0)
    changed = np.flatnonzero(weight)
    if len(subset) != length+1 or not len(changed):
        raise ValueError("empty effect")
    return dict(first=int(changed[0]), fraction=weight[peak >= 1/np.sqrt(2.)].sum()/weight.sum(),
                signs=[int((sign[changed] == s).sum()) for s in (-1, 0, 1)],
                frames=[[int(i), *subset["info"][i]] for i in changed])


def evaluate(parent, probe, dry_run):
    old = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    scores = evidence("163.results", "3359d009a3ab3c9902b2237f324e9ee50ffae2414fb765916197edd404629ed2")["development"]["rows"]
    lock = evidence("169.results", "7e0b740a91029e3b7f057c7c1fabae10f2ce5607d92bae94e428aeeccc649268")
    new = lock["development"]["rows"]
    programs = [e for p in (parent, probe) for e in (p, Path(str(p)+"san"))]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs[:2]] != [
            s.split()[0] for s in lock["binary_sha256"].splitlines()]:
        raise ValueError("parent identity")
    losses = [i for i in range(512) if scores[i]["delta"] >= -.3 > new[i]["delta"]]
    if len(losses) != 31:
        raise ValueError("coverage")
    if dry_run:
        return dict(losses=len(losses))
    setup = setups([programs[:2]])
    background, speech = {}, {}
    for (k, lead), (quiet, cal, bg, noise, refs, _) in setup.items():
        rows, _ = replay(programs, quiet, cal, bg)
        if refs[0].tobytes() != rows["frame"][1:].tobytes():
            raise ValueError("reference drift")
        for key, expected in lock["development"]["controls"].items():
            case, h, first = map(int, key.split("/"))
            if (case, first) != (k, lead):
                continue
            if [window(refs[0], noise, t) for t in (h-50, h+100)] != expected:
                raise ValueError("score drift")
            if key in lock["development"]["recovered"]:
                background[key] = region(rows, h+100, 50)
    if len(background) != 3:
        raise ValueError("background coverage")
    for i in losses:
        r = old[i]
        quiet, cal, bg, noise, refs, voices = setup[r["case"], r["lead"]]
        v = r["scale"]*voices[("original", "mid").index(r["kind"])]
        start = r["hop"]*160
        pair = bg.copy()
        pair[start:start+RATE] += np.column_stack((v, dict(variants(v))[r["mode"]]))
        rows, key = replay(programs, quiet, cal, pair)
        if key != r["sha256"] or measure(rows["frame"][1:], pair, noise, start, v) != new[i]:
            raise ValueError("mix drift")
        speech[str(i)] = region(rows, r["hop"], 100)
    hits = sum(int(s["fraction"] > .5) for s in speech.values())
    return dict(met=bool(hits > 15 and all(b["fraction"] < .5 for b in background.values())),
                hits=hits, columns=["offset", "power", "before", "after", "peak", "sign"],
                speech=speech, background=background)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
