"""Trace two competing hold sources and check a causal C implementation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_digit_release_sources import evaluate as replay, measure, status
from f10_digit_request_gate import summary
from f10_release_waves import evidence, waveform
from f10_trigger_interval import interval


def held(mask, flags, duration):
    j = np.arange(len(mask))
    last = np.maximum.accumulate(np.where(mask & flags, j, -1))
    reset = np.maximum.accumulate(np.where(mask, -1, j))
    return (last > reset) & (j - last < duration)


def check(programs, data, expected):
    for path in programs:
        p = subprocess.run([path], input=data, capture_output=True, timeout=30, check=True)
        if p.stderr or p.stdout != expected:
            raise ValueError("stream mismatch")


def intervention(programs, mode):
    def test(pair, requests, mask, active, y, probes, quiet, cal, noise, start, v, speech, early):
        a, b, extra, long, short = requests
        primary = a | extra
        support = interval(mask, primary & b, b, 18)
        edge = held(mask, extra, 20)
        raw = np.logical_or.reduce(requests)
        direct = mask & (primary | long | short)
        if not np.array_equal(active, direct | support | edge):
            raise ValueError("hold decomposition")
        tail = speech & active & ~raw
        parts = [int((tail & flag).sum()) for flag in
                 (support & ~edge, edge & ~support, support & edge)]
        if sum(parts) != tail.sum():
            raise ValueError("tail coverage")
        changed = mode(mask, primary, b, extra, direct)
        if (changed & ~active).any() or ((changed != active) & mask & raw).any():
            raise ValueError("request drift")
        data = sum(x.astype(np.uint8) << i for i, x in enumerate((mask, *requests))).tobytes()
        check(programs, data, changed.tobytes())
        check(programs, data[:180], changed[:180].tobytes())
        out = waveform(probes, quiet, cal, pair, changed)
        delta = changed != active
        stable = ~(delta | np.r_[False, delta[:-1]])
        if not np.array_equal(y[:, 160], out[:, 160]) or y[stable].tobytes() != out[stable].tobytes():
            raise ValueError("wave drift")
        metrics = measure(out, pair, noise, start, v)
        return dict(stats=status(raw, changed, speech, early, metrics), metrics=metrics,
                    active=int(changed[speech].sum()), tail=parts,
                    removed=np.flatnonzero(delta & speech).tolist(),
                    late=int(delta[early].sum()))
    return test


def reset_support(mask, primary, b, extra, direct):
    return (direct | held(mask, extra, 20) | held(mask, primary & b, 18)
            | held(mask, ~primary & b, 20))


def run(reference, parent, slow, fast, probe, coherence, support, archive, candidate, dry_run,
        pins, mode):
    prior = evidence("434.results", reference)["development"]["rows"]
    programs = [candidate, Path(str(candidate)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != pins:
        raise ValueError("timer identity")
    result = replay("ad2c9e90c6f2e5210086be32c2d2f1f2cb6bbb6b4984224fe80eb795966c42a7", parent, slow, fast, probe, coherence, support,
                    archive, dry_run, intervention=intervention(programs, mode))
    if dry_run:
        return result
    rows = result["rows"]
    if len(rows) != len(prior) or any(any(row[k] != v for k, v in old.items())
                                     for row, old in zip(rows, prior)):
        raise ValueError("baseline drift")
    return dict(overall=summary(rows), weak=summary([r for r in rows if r["peak"] == 750]),
                tails=np.sum([r["paired"]["tail"] for r in rows], axis=0).tolist(),
                late=sum(r["paired"]["late"] for r in rows), rows=rows)


def main(pins, mode):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(run(**vars(cli.parse_args()), pins=pins, mode=mode), allow_nan=False))


if __name__ == "__main__":
    main(["47cec60f37ee97d514420a7d31a252ae50268fdfa96ca92bad76a689a2cbb6ab","c3d4d5b1674b95475558f11e3826d479005abb2195be96ce9f1f0848e2fd2c58"], reset_support)
