"""FE-F10-79: causal shortening on a change in the calibrated power decision."""
import argparse
from functools import partial
import json
from pathlib import Path

import numpy as np

import continuous_motion as continuous
import follow_motion as single
from follow_motion import Follow, validate


class ShortHistory(Follow):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.shortened = False

    def vote(self, start):
        mid = sum(self.levels[i] for i in range(start, start+5))
        high = sum(self.upper[i] for i in range(start, start+5))
        return mid > 2*self.background*max(5., high/self.high)

    def process(self, hop, active):
        if hop.shape != (160, 2) or not np.isfinite(hop).all():
            raise ValueError("invalid input")
        self.shortened = bool(active and self.background and self.high and len(self.levels) >= 10
                              and self.vote(-10) != self.vote(-5))
        if self.shortened:
            for queue in (self.corr, self.signs, self.levels, self.upper):
                while len(queue) > 5:
                    queue.popleft()
        return super().process(hop, active)


def check():
    cls = partial(ShortHistory, background=1., high=1.)
    validate(cls)
    state = cls(np.zeros(161))
    zero = np.zeros((160, 2))
    tone = zero.copy()
    tone[:, 0] = np.cos(np.pi*np.arange(160)/4)
    for _ in range(105):
        state.process(zero, True)
    if len(state.upper) != 101 or state.shortened:
        raise ValueError("silence")
    # Controlled history to verify strict equality and direction of the comparison.
    state.levels.clear()
    state.levels.extend([2.]*5+[3.]*5)
    state.process(zero, True)
    if not state.shortened or any(len(q) != 6 for q in (state.upper, state.levels, state.corr, state.signs)):
        raise ValueError("history shortening")
    state.process(zero, False)
    if state.levels or state.upper or state.shortened:
        raise ValueError("stale history")
    for bg, high in ((0., 1.), (1., 0.)):
        missing = ShortHistory(np.zeros(161), background=bg, high=high)
        for hop in [zero]*10+[tone]*10:
            missing.process(hop, True)
            if missing.shortened:
                raise ValueError("missing calibration")


def paired():
    original = continuous.play
    switches = []

    def play(model, pair, quiet, flags):
        # Single-window pure controls are frozen Follow checks in continuous.run.
        if len(flags) == 101:
            return original(model, pair, quiet, flags)
        state = ShortHistory(quiet, **model.keywords)
        frames = np.pad(pair, ((0, 160), (0, 0))).reshape(-1, 160, 2)
        if len(frames) != len(flags) or len(flags) != 201:
            raise ValueError("coverage")
        out, active, changed = [], [], []
        for i, (frame, flag) in enumerate(zip(frames, flags)):
            out.append(state.process(frame, flag))
            active.append(state.extra)
            if state.shortened:
                changed.append(i)
            if len(state.history) != min(101, i+1) or len(state.levels) > 101:
                raise ValueError("history limit")
        switches.append(changed)
        return np.concatenate(out[1:]), np.asarray(active)

    try:
        continuous.play = play
        result = continuous.run()
    finally:
        continuous.play = original
    old = continuous.evidence("76.results", "89a17f36ab31ee0e734c5df9916a2346eafa4678b6c5cff56822a21c40538d02")["development"]
    if len(switches) != 130 or [r["sha256"] for r in result["rows"]] != [r["sha256"] for r in old["rows"]]:
        raise ValueError("paired inputs")
    result["motion_switches"] = [switches[0], switches[65]]
    for row, changes in zip(result["rows"], [v for i, v in enumerate(switches) if i not in (0, 65)]):
        row["switches"] = changes
    return result


def run(roots):
    check()
    saved = single.Follow
    try:
        single.Follow = ShortHistory
        result = single.run(roots)
    finally:
        single.Follow = saved
    if roots:
        return result
    return dict(single=result, continuous=paired())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", type=Path, nargs=2)
    print(json.dumps(run(parser.parse_args().validation), allow_nan=False))
