"""Same request and mask, changed mid-band reconstruction only."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from f10_digit_release_sources import evaluate as replay, measure, status
from f10_digit_request_gate import summary
from f10_release_waves import evidence, waveform


def initial_mask(programs, quiet, cal, pair):
    data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    data += b"\x01"+pair[:160].astype("=f4").tobytes()
    votes = []
    for p in programs:
        r = subprocess.run([p], input=data, capture_output=True, check=True, timeout=30)
        if r.stderr or len(r.stdout) != 161*4:
            raise ValueError("initial frame")
        votes.append(np.frombuffer(r.stdout, "=f4")[-1])
    if len(set(votes)) != 1 or votes[0] not in (0, 1, 2):
        raise ValueError("initial mask")
    return bool(votes[0])


def pair_test(programs, check_prefix=False):
    def intervene(pair, requests, mask, active, y, baseline, quiet, cal, noise, start, voice, speech, early):
        out = waveform(programs, quiet, cal, pair, active)
        changed = mask & ~active
        # The leading analysis frame is dropped by waveform but its tail enters hop 0.
        initial = initial_mask(baseline+programs, quiet, cal, pair)
        stable = ~(changed | np.r_[initial, changed[:-1]])
        if (not np.array_equal(y[:, 160], out[:, 160])
                or out[stable].tobytes() != y[stable].tobytes()):
            raise ValueError(("intervention drift", np.flatnonzero(y[:, 160] != out[:, 160])[:5],
                              np.flatnonzero(stable & (y != out).any(axis=1))[:10]))
        if check_prefix and np.max(np.abs(voice)) == 750:
            prefix = waveform(programs, quiet, cal, pair[:180*160], active[:180])
            if prefix[:179].tobytes() != out[:179].tobytes():
                raise ValueError("prefix")
        metrics = measure(out, pair, noise, start, voice)
        raw = np.logical_or.reduce(requests)
        return dict(metrics=metrics, stats=status(raw, active, speech, early, metrics),
                    active=int(active[speech].sum()), protected=int(changed.sum()),
                    initial=initial, closed=not bool(mask[early].any()))
    return intervene


def evaluate(reference, parent, slow, fast, probe, coherence, support, archive, candidate, dry_run):
    prior = evidence("437.results", reference)["development"]["rows"]
    programs = [candidate, Path(str(candidate)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["6ec05e985dafeb4ac88d7d144a939bc88a4066e4ee8801afb1a425329ca8e3fa","3016da86cf2550796aea4e206af49406d080c36c7293439cbfdc5112252ee91e"]:
        raise ValueError("candidate identity")
    result = replay("ad2c9e90c6f2e5210086be32c2d2f1f2cb6bbb6b4984224fe80eb795966c42a7", parent, slow, fast, probe, coherence, support, archive,
                    dry_run, intervention=pair_test(programs, True))
    if dry_run:
        return result
    rows = result["rows"]
    if len(rows) != len(prior):
        raise ValueError("coverage")
    for row, original in zip(rows, prior):
        if (any(row[k] != v for k, v in original.items() if k != "paired") or
                row["paired"]["closed"] != (original["paired"]["open"] == 0) or
                row["paired"]["stats"][:4] != row["stats"][:4]):
            raise ValueError("baseline drift")
    return dict(overall=summary(rows), rows=rows,
                closed=summary([r for r in rows if r["paired"]["closed"]]),
                available=summary([r for r in rows if not r["paired"]["closed"]]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
