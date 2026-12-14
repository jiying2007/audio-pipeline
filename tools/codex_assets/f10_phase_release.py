"""FE-F10-213. Decode and verify post-burst release votes without changing output."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_phase_controls import RATE, evidence, render, setups, variants


def decode(word, previous):
    mask = word & 3
    spatial, power, near, hot, rise, release = [(word >> k) & 1 for k in range(2, 8)]
    before, after = (word >> 8) & 31, word >> 13
    hold = before == 19 and power and not ((near or rise) and hot)
    count = min(before+1, 19) if power and not (near or hot or rise) else 0
    if hold:
        count = 19
    expected = 0 if count >= 10 else (1 if spatial else 2 if power or (near and hot) else 0)
    if before != previous or after != count or release != (count >= 10) or mask != expected:
        raise ValueError("release or mask mismatch")
    return [mask, spatial, power, near, hot, rise, release, before, after]


def trace(binaries, probes, quiet, cal, pair):
    original, key = render(binaries, quiet, cal, pair)
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    data += b"".join(bytes([1])+hop.tobytes() for hop in hops)
    raw = None
    for p in probes:
        proc = subprocess.run([p], input=data, capture_output=True, timeout=30, check=True)
        if proc.stderr or (raw is not None and raw != proc.stdout):
            raise ValueError("trace builds")
        raw = proc.stdout
    out = np.frombuffer(raw, "=f4").reshape(len(hops), 161).copy()
    history = []
    previous = 0
    for frame in out:
        word = int(frame[-1])
        if word != frame[-1]:
            raise ValueError("nonintegral trace")
        state = decode(word, previous)
        previous = state[-1]
        history.append(state)
        frame[-1] = state[0]
    if out[1:].tobytes() != original.tobytes():
        raise ValueError("audio or mask drift")
    return np.array(history[1:]), key


def evaluate(parent, probe, dry_run):
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    source = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]
    keys = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries] != [
            s.split()[0] for s in base["binary_sha256"].splitlines()]:
        raise ValueError("parent identity")
    if len(source["rows"]) != 136 or len(keys) != 136:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(keys))
    quiet, cal, lead, _, _, voices = setups([binaries])[5, 1]
    background, _ = trace(binaries, probes, quiet, cal, lead)
    voice = .5*voices[1]
    channels = dict(variants(voice))
    def trial(job):
        i, r = job
        start = 157*160+r["offset"]
        pair = lead.copy()
        pair[start:start+RATE] += np.column_stack((voice, channels[r["mode"]]))
        states, key = trace(binaries, probes, quiet, cal, pair)
        if key != keys[i]["sha256"] or not np.array_equal(
                states[:start//160-1], background[:start//160-1]):
            raise ValueError("stimulus or prefix drift")
        end = start+RATE
        window = slice(end//160, (end+RATE//2+159)//160)
        s = states[window]
        protected = s[:, 0] != 0
        if np.sum(protected & (background[window, 0]==0)) != r["added"]:
            raise ValueError("mask drift")
        held = protected & (s[:, 2]==1) & ((s[:, 3]+s[:, 4])>0) & (s[:, 8]<10)
        return dict(index=i, first=end//160, count=int(protected.sum()), held=int(held.sum()),
                    states=s.tolist())
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(trial, enumerate(source["rows"])))
    majority = sum(2*r["held"]>r["count"] for r in rows)
    return dict(met=majority>=68, majority=majority, rows=rows,
                columns=["mask","spatial","power","near","hot","rise","release","before","after"],
                background=background[255:309].tolist(), background_first=255)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
