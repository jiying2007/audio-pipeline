"""FE-F10-80: compare every C vote and sample with the frozen Follow stream."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

import continuous_motion as continuous
import prior_motion as single
from follow_motion import MID, Follow, evidence, run


def verify(programs, roots):
    fixed = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")
    paired = evidence("76.results", "89a17f36ab31ee0e734c5df9916a2346eafa4678b6c5cff56822a21c40538d02")["development"]
    traces = []
    saved_render, saved_play = single.render, continuous.play

    def compare(pair, flags, quiet, model):
        state = model(quiet)
        frames = np.pad(pair, ((0, 160), (0, 0))).reshape(-1, 160, 2)
        if len(frames) != len(flags):
            raise ValueError("length")
        data = bytearray(quiet.astype("=f4").tobytes())
        data.extend(np.array([state.background, state.high], dtype="=f8").tobytes())
        audio, votes = [], []
        for hop, flag in zip(frames, flags):
            data.append(int(flag))
            data.extend(hop.astype("=f4").tobytes())
            audio.append(state.process(hop, flag))
            votes.append(2 if state.extra else int(not state.band[MID].any()))
        raw = None
        for exe in programs:
            p = subprocess.run([exe], input=data, capture_output=True, check=True, timeout=30)
            if p.stderr or (raw is not None and p.stdout != raw):
                raise ValueError("diagnostic or build mismatch")
            raw = p.stdout
        result = np.frombuffer(raw, dtype="=f4").reshape(len(flags), 161)
        if not np.isfinite(result).all():
            raise ValueError("nonfinite")
        delta = abs(result[:, :160]-np.asarray(audio))
        mismatch = np.flatnonzero(result[:, 160] != votes)
        traces.append(dict(sha256=hashlib.sha256(data).hexdigest(), frames=len(flags),
                           output=hashlib.sha256(raw).hexdigest(), error=float(delta.max()),
                           mismatch=mismatch.tolist(), w=votes.count(1), extra=votes.count(2)))
        return result[1:, :160].astype(float).ravel(), result[:, 160] == 2

    def render(pair, flags, quiet, model):
        if getattr(model, "func", None) is Follow:
            return compare(pair, flags, quiet, model)[0]
        return saved_render(pair, flags, quiet, model)

    def play(model, pair, quiet, flags):
        if len(flags) == 101:
            return saved_play(model, pair, quiet, flags)
        return compare(pair, flags, quiet, model)

    try:
        single.render, continuous.play = render, play
        actual = run(roots)
        sequence = None if roots else continuous.run()
    finally:
        single.render, continuous.play = saved_render, saved_play

    errors, flips = [], []

    def metric(a, b, threshold):
        errors.append(abs(a-b))
        if (a >= threshold) != (b >= threshold):
            flips.append(len(errors)-1)

    def match(a, b):
        if len(a) != len(b):
            raise ValueError("metric coverage")
        for first, second in zip(a, b):
            if first.get("sha256") != second.get("sha256"):
                raise ValueError("input drift")
            yield first, second

    def scores(new, old):
        for a, b in match(new["rows"], old["rows"]):
            metric(a["delta"], b["delta"], -.3)
            if "after" in b:
                for i in range(2):
                    metric(a["after"][i], b["after"][i], 3.)
        for a, b in match(new.get("drops", []), old.get("drops", [])):
            for i in range(2):
                metric(a["drop"][i], b["drop"][i], 3.)
        for a, b in match(new.get("negative", []), old.get("negative", [])):
            metric(a["new"], b["new"], 3.)

    expected = fixed["evaluation" if roots else "development"]
    if actual["calibration"] != expected["calibration"]:
        raise ValueError("calibration")
    scores(actual, expected)
    if sequence:
        scores(sequence, paired)
    if len(traces) != (64 if roots else 282) or len(errors) != (64 if roots else 420):
        raise ValueError((len(traces), len(errors)))
    peak = max(r["error"] for r in traces)
    wrong = sum(len(r["mismatch"]) for r in traces)
    return dict(traces=traces, frames=sum(r["frames"] for r in traces), peak=peak,
                mismatches=wrong, metrics=len(errors), max_db=max(errors), flips=flips,
                met=bool(not flips and not wrong and peak <= .1 and max(errors) <= .001))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", nargs="+", type=Path)
    parser.add_argument("--validation", nargs=2, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.programs, args.validation), allow_nan=False))
