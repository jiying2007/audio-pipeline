"""FE-F10-217. Test strict separation without selecting a threshold."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_phase_controls import RATE, evidence, render, setups, variants


from f10_phase_release import decode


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
    records = np.frombuffer(raw, dtype=[("frame", "=f4", 161), ("ratio", "=f8")])
    out = records["frame"].reshape(len(hops), 161).copy()
    history = []
    previous = 0
    for frame, ratio in zip(out, records["ratio"]):
        word = int(frame[-1])
        if word != frame[-1]:
            raise ValueError("nonintegral trace")
        state = decode(word & ((1 << 18)-1), previous)
        fall = word >> 18
        if fall not in (0, 1) or fall > state[2]:
            raise ValueError("invalid fall bit")
        previous = state[-1]
        if (not np.isfinite(ratio) or (ratio >= 0) != bool(state[2])
                or (0 <= ratio < .25) != bool(fall)):
            raise ValueError("ratio mismatch")
        history.append(state+[fall, ratio])
        frame[-1] = state[0]
    if out[1:].tobytes() != original.tobytes():
        raise ValueError("audio or mask drift")
    return np.array(history[1:]), key


def evaluate(parent, probe, dry_run):
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    fixed = evidence("216.results", "9d2b3a613734f0f98c15398804cb9adc004b6f98d9c1654245783c64a0289aea")["development"]["rows"]
    prior = evidence("213.results", "9cf652c53eadf09e804b1a32e78ea0348760ed8301d83659910bba79952da03c")["development"]["rows"]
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
        if s[:, :9].tolist() != prior[i]["states"]:
            raise ValueError("trace drift")
        hits = np.flatnonzero((states[:, 0] != 0) & (states[:, 9] == 1))
        first = (end+159)//160
        # Each synthesis decision contributes to two consecutive output hops.
        if hits.tolist() != fixed[i]["hits"]:
            raise ValueError("fixed diagnostic drift")
        k = np.arange(len(states))
        eligible = (states[:, 0] != 0) & (states[:, 2] == 1)
        def minimum(window):
            which = np.flatnonzero(eligible & window)
            if not len(which):
                return None
            j = int(which[states[which, 10].argmin()])
            return [float(states[j, 10]), j]
        speech = (k*160 < RATE) | (((k+2)*160 > start) & (k*160 < end))
        return dict(index=i, speech=minimum(speech), post=minimum((k>=first) & (k<first+20)))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(trial, enumerate(source["rows"])))
    ceiling = min(r["speech"][0] for r in rows if r["speech"])
    impossible = sum(r["post"] is None or r["post"][0] >= ceiling for r in rows)
    return dict(met=not impossible, ceiling=ceiling, impossible=impossible, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
