"""Offline comparison of pure post-speech and fully overlapping weak/strong hops."""
import argparse
from itertools import groupby
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_digit_spatial_gain import binaries, clips, evidence, measure, setups, waveform


def observe(programs, quiet, cal, pair, action):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    flags = np.r_[1, 1+action.astype(int)]
    prefix = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    data = prefix+b"".join(bytes([int(f)])+h.tobytes() for f, h in zip(flags, hops))
    raw = None
    for exe in programs:
        p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
        if p.stderr or (raw is not None and raw != p.stdout):
            raise ValueError("trace mismatch")
        raw = p.stdout
    report = np.frombuffer(raw, dtype=[("trace", "=f8", 5), ("out", "=f4", 161)])
    if len(report) != 331 or not np.isfinite(report["trace"]).all():
        raise ValueError("nonfinite or incomplete")
    return report[1:]


def evaluate(pin, original, candidate, archive, dry_run):
    if pin != "685c6550e48daae35aaec1503d8b1d0f10a95ff1c68e90ee37bdfe1971b71450":
        raise ValueError("evidence identity")
    scores = evidence("474.results", pin)["development"]["rows"]
    traces = evidence("464.results", "16ad8ccaf7ac676fe0e3624887c3ab1d058d94067c39a4dcd496e948ecc7f253")["development"]["rows"]
    sources = evidence("445.results", "b2cca865854803afc57c7518ba98bb963a3b3ae538240668f436b68031beb06d")["development"]["rows"]
    base = binaries(original, ["2179d716e0c31cb6bce609bcac26489584bb0a57650b0cd25b4f8c0700d9da2d","e89f7eab32d5f193dd89e2b6c8da424d6643f483be40f4393ee023e9e2d59dfd"])
    probes = binaries(candidate, ["d269a5e6dd86537b4fff3d457557ac56426d80c7a767d4e09b199085117c97f5","f03b92aa6ca3edf40b6623ab2124b3240764ee813e1f53df0379f8914e6d78e5"])
    audio = clips(archive)
    if any(len(x) != 160 for x in (scores, traces, sources)) or len(audio) != 40:
        raise ValueError("coverage")
    jobs = []
    for row, trace, src in zip(scores, traces, sources):
        if any(row[k] != trace[k] or row[k] != src[k] for k in ("index", "k", "peak", "fold")):
            raise ValueError("identity")
        a, b = row["metrics"], row["paired"]["metrics"]
        if a["end"][0] >= 3 > b["end"][0]:
            jobs.append(("tail", row, trace, src))
        if a["delta"] < -.3 <= b["delta"]:
            jobs.append(("voice", row, trace, src))
    if len(jobs) != 20 or sum(j[0] == "tail" for j in jobs) != 8:
        raise ValueError("cohort")
    if dry_run:
        return dict(windows=len(jobs))
    setup = setups([])
    rows = []
    for kind, row, trace, src in jobs:
        quiet, cal, bg, noise = setup[row["k"], 0][:4]
        sha, x = audio[row["index"]]
        if sha != src["sha256"]:
            raise ValueError("audio identity")
        pair = bg.copy()
        start = 140*160+37
        end = start+len(x)
        voice = x*row["peak"]
        pair[start:end] += voice[:, None]
        action = np.zeros(330, bool)
        action[trace["action"]] = True
        y = waveform(base, quiet, cal, pair, action)
        t = observe(probes, quiet, cal, pair, action)
        if (end != trace["end_sample"] or t["out"].tobytes() != y.tobytes()
                or np.flatnonzero(y[:, 160] > 0).tolist() != trace["eligible"]
                or measure(y, pair, noise, start, voice) != row["paired"]["metrics"]):
            raise ValueError("baseline drift")
        lo, hi = (start, end) if kind == "voice" else (end, end+8000)
        j = np.arange(330)
        window = (j*160 >= lo) & ((j+2)*160 <= hi)
        active = window & (t["trace"][:, 4] > 0)
        longest = max((len(list(g)) for v, g in groupby(active) if v), default=0)
        rows.append(dict(kind=kind, key=[row["index"], row["k"], row["peak"]],
                         count=int(window.sum()), longest=longest,
                         hops=np.flatnonzero(active).tolist(), values=t["trace"][active].tolist()))
    summary = {}
    for kind in ("voice", "tail"):
        block = [np.array(r["values"]) for r in rows if r["kind"] == kind and r["values"]]
        vals = np.concatenate(block)
        med = np.stack([np.median(v, axis=0) for v in block])
        summary[kind] = dict(views=len(block), hops=len(vals), low=med.min(0).tolist(),
                             high=med.max(0).tolist(), percentiles=np.percentile(vals, [10, 50, 90], axis=0).tolist())
    return dict(rows=rows, summary=summary)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pin")
    for name in ("original", "candidate", "archive"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
