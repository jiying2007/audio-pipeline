"""ONLINE-24-C. Local coherence diagnostics."""
import argparse
import json

import numpy as np

from motion_loss import evaluate
from online import Spatial, WINDOW

MID = slice(20, 68)
PHASE = np.exp(-2j*np.pi*np.outer(np.arange(-2, 3), np.arange(20, 68))/320)


def coherence(pair):
    x, y = np.fft.rfft(pair.T*WINDOW)[:, MID]
    denom = .5*(np.vdot(x, x).real+np.vdot(y, y).real)
    return float(max((PHASE @ (x*y.conj())).real)/max(denom, 1e-15))


class Observed(Spatial):
    traces = []

    def __init__(self, quiet, mode):
        super().__init__(quiet, mode)
        self.values = []
        self.traces.append(self.values)

    def process(self, hop, active):
        if active:
            self.values.append(coherence(np.vstack((self.previous, hop))))
        return super().process(hop, active)


def audit():
    Observed.traces.clear()
    rows = evaluate(Observed, False)
    if len(Observed.traces) != 52:
        raise ValueError("missing observations")
    records = []
    for i, row in enumerate(rows):
        block = Observed.traces[13*i:13*(i+1)]
        labels = ["motion"]+[r["kind"] for r in row["trials"]]
        summaries = {}
        for label in ("motion", "original", "mid"):
            values = np.concatenate([v for v, k in zip(block, labels) if k == label])
            summaries[label] = np.percentile(values, [10, 50, 90]).tolist()
        records.append(dict(case=row["case"], start=row["start"], **summaries))
    return records


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(audit(), allow_nan=False))
