"""FE-F10-214. Paired shifted-window regression for a release experiment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_motion_timing import RATE, evidence, measure, passed, render, setups, variants
from f10_phase_controls import evaluate as controls


def evaluate(parent, candidate, dry_run):
    locked = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]
    origin = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    programs = [candidate, Path(str(candidate)+"san")]
    if dry_run:
        return controls(parent, True)
    # JSON object keys are strings, while the live controls use integer offsets.
    current = controls(parent, False)
    current["controls"] = {str(k): v for k, v in current["controls"].items()}
    if current != locked:
        raise ValueError("control mismatch")
    quiet, cal, lead, noise, refs, voices = setups([programs])[5, 1]
    voice = .5*voices[1]
    channels = dict(variants(voice))
    def trial(job):
        i, r = job
        start = 157*160+r["offset"]
        pair = lead.copy()
        pair[start:start+RATE] += np.column_stack([voice, channels[r["mode"]]])
        frames, sha = render(programs, quiet, cal, pair)
        if sha != origin[i]["sha256"] or frames[:start//160-1].tobytes() != refs[0][:start//160-1].tobytes():
            raise ValueError("stimulus or prefix drift")
        end = start+RATE
        flags = frames[end//160:(end+RATE//2+159)//160, 160]
        return dict(mode=r["mode"], offset=r["offset"], protected=int(np.count_nonzero(flags)),
                    scores=measure(frames, pair, noise, start, voice))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(trial, enumerate(locked["rows"])))
    before, after = [np.array([passed(r["scores"]) for r in group]) for group in (locked["rows"], rows)]
    gains = np.argwhere(~before & after).tolist()
    losses = np.argwhere(before & ~after).tolist()
    return dict(met=bool(not losses and after[:, 3].any()), gains=gains, losses=losses,
                counts=after.sum(0).tolist(), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
