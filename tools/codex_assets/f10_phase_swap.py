"""FE-F10-215. Diagnostic only: force synthesis votes after known speech offset."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_phase_controls import RATE, evidence, measure, render, setups, variants


def swap(programs, quiet, cal, pair, first, masks):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    if len(masks) != 50 or first < 0 or first+51 > len(hops):
        raise ValueError("window")
    flags = np.ones(len(hops), dtype=np.uint8)
    flags[first+1:first+51] = 2+masks.astype(np.uint8)
    data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    data += b"".join(bytes([flag])+hop.tobytes() for flag, hop in zip(flags, hops))
    raw = None
    for p in programs:
        proc = subprocess.run([p], input=data, capture_output=True, timeout=30, check=True)
        if proc.stderr or (raw is not None and raw != proc.stdout):
            raise ValueError("build drift")
        raw = proc.stdout
    result = np.frombuffer(raw, "=f4").reshape(len(hops), 161)[1:]
    if not np.isfinite(result).all():
        raise ValueError("nonfinite")
    return result


def evaluate(parent, probe, dry_run):
    old = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]
    trace = evidence("213.results", "9cf652c53eadf09e804b1a32e78ea0348760ed8301d83659910bba79952da03c")["development"]["rows"]
    keys = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    if not len(trace) == len(keys) == len(old["rows"]) == 136:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(trace))
    quiet, cal, lead, noise, refs, voices = setups([binaries])[5, 1]
    header = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    for p in probes:
        for flag in (0, 5):
            res = subprocess.run([p], input=header+bytes([flag])+bytes(1280),
                                 capture_output=True, timeout=30)
            if res.returncode != 31 or res.stdout or res.stderr:
                raise ValueError("invalid command accepted")
    voice = .5*voices[1]
    channels = dict(variants(voice))
    def trial(job):
        i, r = job
        start = 157*160+r["offset"]
        pair = lead.copy()
        pair[start:start+RATE] += np.column_stack((voice, channels[r["mode"]]))
        original, sha = render(binaries+probes, quiet, cal, pair)
        if sha != keys[i]["sha256"] or measure(original, pair, noise, start, voice) != r["scores"]:
            raise ValueError("anchor drift")
        first = (start+RATE+159)//160
        forced = swap(probes, quiet, cal, pair, first, refs[0][first:first+50, 160])
        if (forced[:first].tobytes() != original[:first].tobytes()
                or forced[first+51:].tobytes() != original[first+51:].tobytes()
                or forced[:, 160].tobytes() != original[:, 160].tobytes()):
            raise ValueError("state or boundary drift")
        s = measure(forced, pair, noise, start, voice)
        if s["delta"] != r["scores"]["delta"] or s["gap"] != r["scores"]["gap"]:
            raise ValueError("voice drift")
        reentry = any(v[0] and v[4] and not v[3] and v[7]>=10 for v in trace[i]["states"])
        return dict(index=i, reentry=reentry, first=first, end=s["end"],
                    tail=int(np.count_nonzero(forced[first+50]!=original[first+50])))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(trial, enumerate(old["rows"])))
    if sum(r["reentry"] for r in rows) != 109:
        raise ValueError("partition")
    return dict(met=bool(all(min(r["end"]) >= 3 for r in rows)), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
