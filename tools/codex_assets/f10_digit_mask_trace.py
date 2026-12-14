"""Classify the digit development set by the reason for a zero mask."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_digit_release_sources import evaluate as replay
from f10_release_waves import evidence


def trace(programs, quiet, cal, pair, active, mask, y):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    payload = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    payload += b"".join(bytes([int(v)])+hop.tobytes() for v, hop in zip(np.r_[1, 1+active], hops))
    raw = None
    for p in programs:
        r = subprocess.run([p], input=payload, capture_output=True, check=True, timeout=30)
        if r.stderr or (raw is not None and r.stdout != raw):
            raise ValueError("trace builds")
        raw = r.stdout
    frames = np.frombuffer(raw, "=f4").reshape(len(hops), 161).copy()
    word = frames[:, 160].astype(int)
    if not np.array_equal(word, frames[:, 160]):
        raise ValueError("nonintegral trace")
    frames[:, 160] = word & 3
    if frames[1:].tobytes() != y.tobytes() or not np.array_equal(mask, (word[1:] & 3) > 0):
        raise ValueError("wave drift")
    spatial, power, near, hot, rise, release = [(word >> k) & 1 for k in range(2, 8)]
    before, after = (word >> 8) & 31, word >> 13
    hold = (before == 19) & (power == 1) & (((near | rise) & hot) == 0)
    count = np.where(hold, 19, np.where((power == 1) & ((near | hot | rise) == 0),
                                       np.minimum(19, before+1), 0))
    if (not np.array_equal(before, np.r_[0, after[:-1]]) or not np.array_equal(count, after)
            or not np.array_equal(count >= 10, release)):
        raise ValueError("state")
    vote = word & 3
    pending = np.where(spatial, 1, np.where(power | (near & hot), 2, 0))
    if not np.array_equal(vote, np.where(release & (vote == 0), 0, pending)):
        raise ValueError("mask")
    return np.column_stack((vote, release, spatial, power, near, hot, rise))[1:]


def evaluate(reference, parent, slow, fast, probe, coherence, support, archive, diagnostic, dry_run):
    prior = evidence("434.results", reference)["development"]
    expected = evidence("436.results", "5a2d326ad29e169f46fe9dfd87d60d1006facb5fb67d387bb53e884ff3346711")["development"]["totals"]
    programs = [diagnostic, Path(str(diagnostic)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["c9eb499e22684994e5d953dd6eaa46c0409b96b0edbc3d32e2e688eb4551ffad","a927eb2c2ed9f278a05f99755d0d17fe1cfd5975374148da3b468845a30985ef"]:
        raise ValueError("diagnostic identity")

    def inspect(pair, requests, mask, active, y, baseline, quiet, cal, noise, start, v, speech, early):
        state = trace(programs, quiet, cal, pair, active, mask, y)
        vote, release, spatial, power, near, hot, rise = state[early].T
        closed = vote == 0
        return dict(open=int((~closed).sum()), released=int(release[closed].sum()),
                    inactive=int((closed & (release == 0)).sum()),
                    counts=state[early, 2:].sum(axis=0).tolist(),
                    late=int(mask[early.stop:early.stop+30].sum()),
                    trace=state[early].astype("u1").tobytes().hex())

    results = replay("ad2c9e90c6f2e5210086be32c2d2f1f2cb6bbb6b4984224fe80eb795966c42a7", parent, slow, fast, probe, coherence, support, archive,
                     dry_run, intervention=inspect)
    if dry_run:
        return results
    rows = results["rows"]
    if ([{k: v for k, v in r.items() if k != "paired"} for r in rows] != prior["rows"]
            or sum(bool(r["paired"]["open"]) for r in rows) != expected["early"][2]
            or sum(r["paired"]["open"] for r in rows) != expected["early_hops"][2]
            or sum(r["paired"]["late"] for r in rows) != expected["late_hops"][2]):
        raise ValueError("baseline drift")
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive", "diagnostic"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
