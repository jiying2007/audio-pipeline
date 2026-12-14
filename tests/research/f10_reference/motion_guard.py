"""ONLINE-24-G. Causal coherence protection in the development reference."""
import argparse
from collections import deque
import json

import numpy as np

from motion_corr import MID, coherence
from motion_loss import evaluate, render
from online import Spatial


class Guard(Spatial):
    threshold = .75

    def __init__(self, quiet, mode="mean"):
        super().__init__(quiet, mode)
        self.corr = deque(maxlen=101)

    def process(self, hop, active):
        if hop.shape != (160, 2) or not np.isfinite(hop).all():
            raise ValueError("invalid input")
        if active:
            self.corr.append(coherence(np.vstack((self.previous, hop))))
        else:
            self.corr.clear()
        self.band[MID] = not (self.corr and sum(self.corr) >= self.threshold*len(self.corr))
        return super().process(hop, active)


class Half(Guard):
    threshold = 1/np.sqrt(2)


def check(cls):
    rng = np.random.RandomState(24)
    x = rng.randn(240*160, 2)
    x[:120*160, 1] = x[:120*160, 0]
    q = np.zeros(161)
    flags = np.ones(241, bool)
    flags[120:125] = False
    ref = render(x, flags, q, cls)
    changed = x.copy()
    changed[80*160:] = 0
    if not np.array_equal(ref[:79*160], render(changed, flags, q, cls)[:79*160]):
        raise ValueError("noncausal output")
    state = cls(q, "mean")
    for hop in x[:120*160].reshape(-1, 160, 2):
        state.process(hop, True)
    if len(state.corr) != 101 or state.band[MID].any():
        raise ValueError("missing protection")
    for bad in (np.zeros((2, 160)), np.full((160, 2), np.nan)):
        try:
            state.process(bad, True)
        except ValueError:
            continue
        raise ValueError("accepted invalid hop")
    state.process(np.zeros((160, 2)), False)
    if state.corr or state.history or not state.band[MID].all():
        raise ValueError("stale protection")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--half", action="store_true")
    cls = Half if parser.parse_args().half else Guard
    check(cls)
    print(json.dumps(evaluate(cls, False), allow_nan=False))
