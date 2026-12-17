"""FE-F10-168. Trace the mid-band gain before overlap synthesis."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_motion_background import window
from f10_motion_timing import evidence, setups


def trace(programs, setup):
    quiet, cal, pair, _, refs, _ = setup
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    data = (quiet.astype("=f4").tobytes()
            + np.array([cal["background"], cal["high"]], "=f8").tobytes()
            + b"".join(bytes([1])+h.tobytes() for h in hops))
    outputs = []
    for exe in programs:
        result = subprocess.run([exe], input=data, check=True, capture_output=True, timeout=30)
        if result.stderr:
            raise ValueError("stderr")
        outputs.append(result.stdout)
    rows = np.frombuffer(outputs[2], dtype=[("power", "=f8", 4), ("frame", "=f4", 161)])
    if (len(rows) != 331 or outputs[0] != outputs[1] or outputs[2] != outputs[3]
            or rows["frame"].tobytes() != outputs[0]
            or rows["frame"][1:].tobytes() != refs[0].tobytes()):
        raise ValueError("trace drift")
    p, stereo, noise, gain = rows["power"].T
    expected = np.maximum(.5, (p-noise)/np.maximum(p, 1e-15))
    mask = rows["frame"][:, 160]
    if (not np.isfinite(rows["power"]).all() or (rows["power"] < 0).any()
            or not np.array_equal(gain, 1.+(expected-1).astype("f4").astype(float))):
        raise ValueError("gain")
    return np.column_stack((p, stereo, noise, gain, mask, np.where(mask, 1., gain)))


def summarize(fields, start):
    # Output hop i combines the tail of analysis i and the head of i+1.
    p, stereo, noise, _, mask, applied = fields[start:start+51].T
    if len(p) != 51 or min(p.sum(), noise.sum()) <= 0:
        raise ValueError("window")
    return dict(above_floor=int((p > 2*noise).sum()), protected=int((mask != 0).sum()),
                fraction=p[p > 2*noise].sum()/p.sum(), top5=np.sort(p)[-5:].sum()/p.sum(),
                stereo_to_noise=stereo.sum()/noise.sum(),
                weighted_gain_sq=(p*applied**2).sum()/p.sum())


def evaluate(parent, probe, dry_run):
    lock = evidence("163.results", "3359d009a3ab3c9902b2237f324e9ee50ffae2414fb765916197edd404629ed2")
    controls = evidence("166.results", "e53e6181c2ea62b6df39e084f7a1ac9e52f6c1f45544fb0a7374e4d57d04a04c")["development"]["controls"]
    programs = [e for p in (parent, probe) for e in (p, Path(str(p)+"san"))]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs[:2]] != [
            s.split()[0] for s in lock["binary_sha256"].splitlines()]:
        raise ValueError("parent identity")
    if dry_run:
        return dict(controls=len(controls))
    setup = setups([programs[:2]])
    fields = {k: trace(programs, v) for k, v in setup.items()}
    stats = {}
    for key, expected in controls.items():
        k, h, lead = map(int, key.split("/"))
        _, _, _, noise, refs, _ = setup[k, lead]
        starts = [h-50, h+100]
        if [window(refs[0], noise, t) for t in starts] != expected:
            raise ValueError("control drift")
        stats[key] = [summarize(fields[k, lead], t) for t in starts]
    return dict(met=all(stats[f"5/{h}/0"][1]["fraction"] > .5 for h in (150, 157, 166)),
                stats=stats, columns=["primary", "stereo", "noise", "gain", "mask", "applied"],
                frames={f"{k}/{lead}": v.tolist() for (k, lead), v in fields.items()})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
