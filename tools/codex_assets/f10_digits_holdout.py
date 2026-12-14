"""One-shot FSDD evaluation. No archive members or waveforms are exported."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path

import numpy as np

from f10_digits_evaluation import inspect_archive
from f10_public_jump import controls, evidence, measure, packed, pinned, run, signals


def capture(roots, key, x):
    backend, profile, jump = key
    echo, ref, _ = signals("jump" if jump else "echo")
    data = packed(echo+x, ref)
    a, b, c = [run(root/backend/"f10_stream", profile, data) for root in roots]
    for y in (a, c):
        if (not np.array_equal(b["audio"][:, :3], y["audio"][:, :3])
                or not np.array_equal(b["shadow"], y["shadow"])):
            raise ValueError("upstream drift")
    return np.stack([b["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3],
                     c["audio"][:, 3]]).astype(float)


def score(y, pure, x):
    arms = [measure(v, x, 0, 1) for v in y]
    paired = [measure(v, x, 0, 1) for v in y-pure]
    windows = []
    for w in ("onset", "late"):
        if "relative_error" not in arms[0][w]:
            windows.append(None)
            continue
        windows.append(dict(mixed=[a[w]["relative_error"] for a in arms],
                            paired=[a[w]["relative_error"] for a in paired],
                            projection=[a[w]["projection"] for a in arms]))
    return windows


def decisions(windows, weak):
    valid = None not in windows

    def original(i):
        return valid and all(v["mixed"][i] <= v["mixed"][0] for v in windows) and (
            not weak or windows[1]["projection"][i]-windows[1]["projection"][0] >= .03)

    def local(i, j):
        return valid and all(w[k][i] <= w[k][j] for w in windows for k in ("mixed", "paired"))

    return dict(valid=valid, before=bool(original(2)), after=bool(original(3)),
                before_joint=bool(original(2) and local(2, 1)),
                joint=bool(original(3) and local(3, 1)), regression=bool(valid and not local(3, 2)))


def evaluate(archive, prior, parent, root, dry_run):
    controls(prior, False)
    pinned(parent, False, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    candidate = evidence("286.results", "a5cac2c5b2f737fd07854a35bcff328a99ec251916e6f57394d935ba22281aad")
    retest = evidence("287.results", "fee204a2b374787f75cab5e99807fbb2bdf2d1dc6e9478e0c57cd0ff7c41104b")
    if not (candidate["development"]["met"] and retest["development"]["met"]
            and retest["carrier"]["met"] and all(r["after"] for r in retest["development"]["rows"])):
        raise ValueError("development gate")
    pinned(root, False, candidate)
    identity, clips = inspect_archive(archive)
    if identity != evidence("285.results", "806ce83d63bf3247e30d849489d9b59553f990cda2c1245e369598945e15ede1")["inputs"]:
        raise ValueError("input drift")
    keys = list(product(("mdf", "nlms"), ("call", "assistant"), (False, True)))
    jobs = list(product(range(len(clips)), (750, 3000), keys))
    if len(jobs) != 96 or len(keys) != 8:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs), controls=len(keys))
    roots = prior, parent, root
    zero = np.zeros(64000)
    echoes, checks = {}, []
    for key in keys:
        echoes[key] = capture(roots, key, zero)
        power = [measure(v, zero, 0, 1) for v in echoes[key]]
        checks.append(dict(key=key, power=power, met=bool(all(
            power[3][w]["power"] <= power[2][w]["power"] for w in ("onset", "late")))))

    def evaluate_one(job):
        index, level, key = job
        x = np.pad(np.rint(level*clips[index]), (32000, 0))
        y = capture(roots, key, x)
        if not np.array_equal(y[:, :200], echoes[key][:, :200]):
            raise ValueError("prefix")
        windows = score(y, echoes[key], x)
        return dict(clip=index, peak=level, key=key, windows=windows,
                    **decisions(windows, level == 750))

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(evaluate_one, jobs))
    gains = sum(r["after"] and not r["before"] for r in rows)
    losses = sum(r["before"] and not r["after"] for r in rows)
    regressions = sum(r["regression"] for r in rows)
    return dict(met=bool(gains and not (losses or regressions) and all(r["joint"] for r in rows)
                         and all(v["met"] for v in checks)), controls=checks, rows=rows,
                gains=gains, losses=losses, regressions=regressions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "prior", "parent", "root"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
