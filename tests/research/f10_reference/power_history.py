"""FE-F10-84 paired decision audit. Run as a standalone process."""
import argparse
import json
from pathlib import Path

import paired_training as replay


def audit(control, programs):
    expected = replay.evidence("83.results", "7efde3f44abb146f22c933a0b9d98fd62e37c26a2a8101581c167a690311f6b3")["development"]
    trace = []
    play = replay.play

    def recorded(exes, quiet, mid, high, payload):
        y, votes = play(exes, quiet, mid, high, payload)
        trace.append("".join(map(str, votes.astype(int).ravel())))
        return y, votes

    replay.play = recorded
    try:
        if replay.run([control]) != expected:
            raise ValueError("control drift")
        baseline = trace.copy()
        trace.clear()
        result = replay.run(programs)
    finally:
        replay.play = play
    if len(baseline) != 132 or len(trace) != 132:
        raise ValueError("trace count")
    for a, b in zip(baseline, trace):
        if any((x == "1") != (y == "1") for x, y in zip(a, b)):
            raise ValueError("spatial decision drift")
    for group in ("rows", "pure"):
        for old, new in zip(expected[group], result[group]):
            if any(new[key] != old[key] for key in ("case", "train", "sha256")):
                raise ValueError("input drift")
    return dict(development=result, control=baseline, candidate=trace)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("programs", nargs=2, type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.control, args.programs), allow_nan=False))
