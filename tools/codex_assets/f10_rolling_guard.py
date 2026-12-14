"""FE-F10-160. Byte comparisons and source-level operation counts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_gap_paths import digest
from f10_jump_power import pinned
from f10_jump_trace import THRESHOLD
from f10_voice_ceiling import evidence, measure, packed, run, signals, wave


def check():
    rng = np.random.default_rng(160)
    for ref in (np.zeros(479, dtype=np.int64), np.full(479, -32768),
                np.full(479, 32767), rng.integers(-32768, 32768, size=479),
                np.resize(np.array([-32768, 32767, 0]), 479)):
        power = ref[319:]@ref[319:]
        for lag in range(320):
            start = 319-lag
            if lag:
                power += ref[start]**2-ref[start+160]**2
            if power != ref[start:start+160]@ref[start:start+160]:
                raise ValueError("rolling energy")


def inputs():
    base = evidence("158.results", "36c23653da7ca3c4302ac90e3a8ad21f96841a0e4510b7d6ed0e34536389c746")
    extra = evidence("159.results", "102e95db88ba6efd28e56261f8eeb68cc1c248a19fafeb665fd2618116d297c8")
    jobs = list(base["development"]["rows"])
    for r in extra["development"]["rows"]:
        for scene in ("echo", "weak"):
            jobs.append(dict(scene=scene, delay=r["delay"], backend=r["backend"],
                             profile=r["profile"], out=r[scene]["out"], restored=r[scene]["restored"]))
    if len(jobs) != 88:
        raise ValueError("coverage")
    return base, jobs


def stimulus(r):
    if "delay" not in r:
        return wave(r["hz"]) if r["hz"] else signals(r["scene"])
    d = r["delay"]
    echo, ref, x = signals("echo")
    echo[32000:] = echo[32000-d:-d].copy()
    if r["scene"] == "weak":
        x = signals("weak")[2]
    return echo+x, ref, x


def counts(a, ref, restored):
    power = (a["audio"].astype(float)**2).sum(2)
    active = np.flatnonzero((a["active"] == 1) & (power[:, 1] <= power[:, 0]*10**.03))
    marked = []
    lengths = []
    for i in active:
        end = int(i)*160
        if end < 160:
            raise ValueError("missing residual history")
        v = a["shadow"][i-1]
        window = np.pad(ref[max(0, end-479):end].astype(float), (max(0, 479-end), 0))
        corr = np.correlate(window, v, "valid")[::-1]
        sums = np.r_[0., np.cumsum(window**2)]
        norm = (sums[160:]-sums[:-160])[::-1]
        hit = np.flatnonzero(corr**2 > THRESHOLD*(v@v)*norm)
        if hit.size:
            marked.append(int(i))
        lengths.append(int(hit[0])+1 if hit.size else 320)
    if marked != restored:
        raise ValueError("early exit drift")
    return dict(calls=len(active), lags=sum(lengths), hits=len(marked))


def trial(parent, root, san, r):
    mic, ref, x = stimulus(r)
    data = packed(mic, ref)
    path = Path(r["backend"].lower()+("san" if san else ""))/"f10_stream"
    a, b = [run(folder/path, r["profile"], data) for folder in (parent, root)]
    if a.tobytes() != b.tobytes() or measure(b["audio"][:, 3], x, 0, 1) != r["out"]:
        raise ValueError("stream drift")
    return dict(sha256=digest(b.tobytes()), **counts(b, ref, r["restored"]))


def evaluate(parent, root, san, dry_run):
    check()
    base, jobs = inputs()
    pinned(parent, san, base)
    if dry_run:
        return dict(views=len(jobs))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(lambda r: trial(parent, root, san, r), jobs))
    calls = sum(r["calls"] for r in rows)
    lags = sum(r["lags"] for r in rows)
    old = 160*lags
    new = 160*calls+2*(lags-calls)
    return dict(met=new < old, calls=calls, lags=lags, squares=[old, new],
                cross_terms=old, extra_reads=2*(lags-calls), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
