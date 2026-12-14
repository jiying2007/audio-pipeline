"""FE-F10-172. Fixed paired spectral diagnostics on development streams."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_mid_peak import evaluate as replay
from f10_motion_timing import RATE, evidence, setups


def features(x, start, arm):
    raw = np.pad(x.astype("=f4"), (160, 160))
    frames = raw[:-160].reshape(-1, 160)
    hops = np.column_stack((frames, raw[160:].reshape(-1, 160)))
    spectrum = np.fft.rfft(hops*np.sin(np.arange(320)*np.pi/320))[:, 20:68]
    power = np.abs(spectrum)**2
    out = {}
    for offset, p, original, capped, _, _ in arm["frames"]:
        i = start+offset
        if i <= 0 or i >= len(power) or p <= 0:
            raise ValueError("frame")
        a, b = power[i], power[i-1]
        err = abs(a.sum()/p-1)
        if err > 1e-5 or b.sum() <= 0:
            raise ValueError("spectrum drift")
        normalized = a/a.sum()
        similarity = np.dot(a, b)/(np.linalg.norm(a)*np.linalg.norm(b))
        out[i] = [p*(original-capped)**2, normalized@normalized,
                  normalized[:24].sum(), similarity, err]
    return out


def compare(views, background):
    noise = np.array(list(background.values()))
    weights = noise[:, 0]/noise[:, 0].sum()
    result = []
    for records in views:
        mix = np.array(list(records.values()))
        delta = mix[:, None, 1:4]-noise[None, :, 1:4]
        win = (delta > 0)+.5*(delta == 0)
        result.append(np.average((win*weights[None, :, None]).sum(1), axis=0, weights=mix[:, 0]))
    return np.mean(result, axis=0).tolist()


def evaluate(parent, probe, dry_run):
    lock = evidence("170.results", "e8fbc1d543dd22aac115e828a593633c0879be2b29a727acf7a8954efb8db682")
    rows = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    for p, line in zip((probe, Path(str(probe)+"san")), lock["binary_sha256"].splitlines()):
        if hashlib.sha256(p.read_bytes()).hexdigest() != line.split()[0]:
            raise ValueError("probe identity")
    result = replay(parent, probe, dry_run)
    if dry_run:
        return result
    if result != lock["development"]:
        raise ValueError("trace mismatch")
    setup = setups([])
    background, speech, groups = {}, {}, {}
    for key, arm in result["background"].items():
        k, h, lead = map(int, key.split("/"))
        bg = setup[k, lead][2]
        for i, v in features(bg[:, 0], h+100, arm).items():
            if background.setdefault(i, v) != v:
                raise ValueError("overlap mismatch")
    for key, arm in result["speech"].items():
        r = rows[int(key)]
        _, _, bg, _, _, voices = setup[r["case"], r["lead"]]
        x = bg[:, 0].copy()
        start = r["hop"]*160
        x[start:start+RATE] += r["scale"]*voices[("original", "mid").index(r["kind"])]
        speech[key] = features(x, r["hop"], arm)
        fingerprint = hashlib.sha256(x.astype("=f4").tobytes()).hexdigest()
        groups.setdefault(fingerprint, []).append(key)
    # Preserve differences due to the second microphone within each primary group.
    grouped = [compare([speech[k] for k in keys], background) for keys in groups.values()]
    win = compare(speech.values(), background)
    return dict(met=all(x > .5 for x in win), win=win, equal_primary=np.mean(grouped, axis=0).tolist(),
                groups=list(groups.values()), columns=["weight", "concentration", "low", "cos", "error"],
                background=background, speech=speech)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
