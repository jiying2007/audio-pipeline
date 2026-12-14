"""FE-F10-205. Synthetic nonstationary near-end controls, no public audio."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_fraction_guard import compare, errors, evidence, measure, packed, pinned, run, signals, wave


def envelope(case):
    x = wave(3376)[2]
    t = np.arange(64000)-32000
    if case == "flat":
        return x
    if case == "cos":
        return np.rint(x*(1+np.cos(2*np.pi*t/4000))/2)
    delay = {"pause": 0, "shift": 80}[case]
    phase = (t-delay) % 4000
    ramp = np.clip(np.minimum(phase, 2400-phase), 0, 160)
    return np.rint(x*(1-np.cos(np.pi*ramp/160))/2)


def verify_inputs():
    a, b = envelope("pause"), envelope("shift")
    if (np.any(a[:32000]) or np.any(b[:32080]) or np.any(a[34400:36000])
            or np.any(b[34480:36080]) or not np.any(a[36000:36160])):
        raise ValueError("pause alignment")


def replay(paths, profile, target):
    echo, ref, _ = signals("jump")
    data = packed(echo+target, ref)
    a, b = [run(path, profile, data) for path in paths]
    if (a["audio"][:, :3].tobytes() != b["audio"][:, :3].tobytes()
            or a["shadow"].tobytes() != b["shadow"].tobytes()):
        raise ValueError("upstream")
    return a, b


def outputs(pair):
    a, b = pair
    return np.stack([a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3]]).astype(float)


def score(pair, control, target):
    if any(a[:200].tobytes() != b[:200].tobytes() for a, b in zip(pair, control)):
        raise ValueError("unpaired prefix")
    y = outputs(pair)
    normal, old, new = [measure(v, target, 0, 1) for v in y]
    response = (y-outputs(control))[1:]
    prior, out = [measure(v, target, 0, 1) for v in response]
    delta = errors(out, prior)
    t = target[48000:63840].reshape(99, 160)/32768
    energy = np.sum(t*t)
    if not energy:
        raise ValueError("silent late window")
    squared = (response[:, 301:]-t)**2
    frames = (squared[1]-squared[0]).sum(1)/energy
    if abs(frames.sum()-delta[1]) > 1e-10:
        raise ValueError("error decomposition")
    return dict(before=compare("weak", normal, old), after=compare("weak", normal, new),
                scores=[normal, old, new], mixed=errors(new, old), paired=delta,
                frames=frames.tolist())


def group(paths, key, anchors):
    backend, profile = key
    zero = np.zeros(64000)
    control = replay(paths, profile, zero)
    pure = [measure(v, zero, 0, 1) for v in outputs(control)]
    safe = compare("echo", pure[0], pure[2]) and all(
        pure[2][w]["power"] <= pure[1][w]["power"] for w in ("onset", "late"))
    rows = []
    for case in ("flat", "cos", "pause", "shift"):
        for sign in (1, -1):
            target = sign*envelope(case)
            row = score(replay(paths, profile, target), control, target)
            if case == "flat" and row["scores"][2] != anchors[backend, profile, sign]:
                raise ValueError("anchor drift")
            rows.append(dict(backend=backend, profile=profile, case=case, sign=sign, **row))
    return dict(safe=bool(safe), pure=pure, rows=rows)


def evaluate(parent, root, san, dry_run):
    verify_inputs()
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    source = evidence("201.results", "d98ee5bcd8df25e78da933daa306c53309db87a4c3ae37b9a1e0e54b3f638724")
    pinned(root, san, source)
    anchors = {(r["backend"], r["profile"], r["sign"]): r["score"]
               for r in source["development"]["rows"] if r["hz"] == 3376 and r["sign"]}
    if len(anchors) != 8:
        raise ValueError("coverage")
    if dry_run:
        return dict(anchors=len(anchors))
    def execute(key):
        path = Path(key[0].lower()+("san" if san else ""))/"f10_stream"
        return group([parent/path, root/path], key, anchors)
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups = list(pool.map(execute, [(b, p) for b in ("MDF", "NLMS")
                                         for p in ("call", "assistant")]))
    failures = [r["case"] for g in groups for r in g["rows"]
                if r["paired"][1] > 0 and r["mixed"][1] <= 0]
    return dict(met=bool(failures and "flat" not in failures), groups=groups)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
