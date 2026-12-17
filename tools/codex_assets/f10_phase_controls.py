"""FE-F10-211. Compare post-burst windows against matched no-second-burst streams."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_motion_timing import RATE, evidence, measure, render, setups, variants
from two_bursts import bands


def evaluate(candidate, dry_run):
    source = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    old = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    scores = evidence("178.results", "0eee4a369be9e47bbcb97015182d9364c398668c89f5b75f29a83ab470810eb4")["phase"]["scores"]
    binaries = [candidate, Path(str(candidate)+"san")]
    hashes = [line.split()[0] for line in source["binary_sha256"].splitlines()]
    if hashes != [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries]:
        raise ValueError("candidate drift")
    if len(old) != 136 or len(scores["phase_voice"]) != 136:
        raise ValueError("phase coverage")
    if dry_run:
        return dict(views=len(old))
    quiet, cal, lead, noise, refs, voices = setups([binaries])[5, 1]
    ref, = refs
    voice = .5*voices[1]
    controls, rows = {}, []
    for mode, other in variants(voice):
        for offset in range(-320, 321, 40):
            start = 157*160+offset
            pair = lead.copy()
            pair[start:start+RATE] += np.column_stack((voice, other))
            frames, sha = render(binaries, quiet, cal, pair)
            i = len(rows)
            if sha != old[i]["sha256"] or frames[:start//160-1].tobytes() != ref[:start//160-1].tobytes():
                raise ValueError("input or prefix drift")
            result = measure(frames, pair, noise, start, voice)
            if (result["delta"] != scores["phase_voice"][i] or result["gap"] != scores["gap"][i]
                    or result["end"] != scores["end"][i]):
                raise ValueError("score drift")
            end = start+RATE
            w = slice(end, end+RATE//2)
            # Include output hops overlapping the window. A flag can also affect the next hop.
            hops = slice(end//160, (w.stop+159)//160)
            baseline = ref[:, :160].astype(float).ravel()[w]
            candidate_audio = frames[:, :160].astype(float).ravel()[w]
            mid, high = 10*np.log10(bands(noise[w, 0])/bands(baseline))
            a, b = ref[hops, 160], frames[hops, 160]
            controls[offset] = dict(mid=mid, high=high, protected=int(np.count_nonzero(a)))
            rows.append(dict(mode=mode, offset=offset, scores=result,
                             added=int(np.sum((a==0) & (b!=0))),
                             removed=int(np.sum((a!=0) & (b==0))),
                             differing=int(np.count_nonzero(baseline!=candidate_audio))))
    if len(controls) != 17 or len(rows) != 136:
        raise ValueError("incomplete controls")
    restored = sum(int(c["mid"]>=3) for c in controls.values())
    added = sum(r["added"]>0 for r in rows)
    return dict(met=restored>=9 and added>68 and all(r["scores"]["end"][0]<3 for r in rows),
                restored=restored, added=added, controls=controls, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
