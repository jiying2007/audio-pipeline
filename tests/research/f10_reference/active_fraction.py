"""FE-F10-71: test a majority within the two attenuated bands only."""
import argparse
import json
from pathlib import Path

import numpy as np

import mid_fraction as experiment
from array_motion import evidence
from guard_direction import validate
from online import WINDOW


def majority(frame):
    p = abs(np.fft.rfft(frame*WINDOW))**2
    return p[20:68].sum() > p[68:150].sum()


def run(roots):
    saved = experiment.majority
    original = experiment.bench.SyncGuard
    try:
        experiment.majority = majority
        experiment.bench.SyncGuard = experiment.MidGuard
        validate(experiment.MidGuard)
        t = np.arange(320)
        tones = {str(k): bool(majority(np.cos(2*np.pi*k*t/320))) for k in (0, 10, 40, 100, 160)}
        if majority(np.zeros(320)) or not tones["40"] or tones["100"]:
            raise ValueError("silence or in-band response")
        state = experiment.MidGuard(np.zeros(161))
        state.process(np.column_stack((np.cos(2*np.pi*40*t[:160]/320), np.zeros(160))), True)
        if state.band[20:68].any():
            raise ValueError("missing second mic")
        if roots:
            result = experiment.bench.evaluate(*roots)
            for row in result["rows"]:
                row["results"]["mid"] = row["results"].pop("sync")
            return result
        result = experiment.bench.run()
        result["tone_votes"] = tones
        old = evidence("70.results", "7b449850986def5d6a9842d2fed72b5fb132ccecbc71b8802ba9f128b5f8e1f9")["development"]
        if [r["sha256"] for r in result["rows"]] != [r["sha256"] for r in old["rows"]]:
            raise ValueError("input drift")
        for a, b in zip(result["negative"], old["negative"]):
            if any(a[k] != b[k] for k in ("case", "start", "lag", "scale", "w")):
                raise ValueError("control drift")
        return result
    finally:
        experiment.bench.SyncGuard = original
        experiment.majority = saved


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", type=Path, nargs=2)
    print(json.dumps(run(parser.parse_args().validation), allow_nan=False))
