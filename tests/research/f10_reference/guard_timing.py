"""ONLINE-25. Reconcile decisions and delay tracks on the development set."""
import argparse
import json
from collections import Counter

import numpy as np

from motion_corr import MID, PHASE
from motion_guard import Half
from motion_loss import evaluate
from online import REFERENCE, WINDOW


class Track(Half):
    streams = []

    def __init__(self, quiet, mode):
        super().__init__(quiet, mode)
        self.frames = []
        self.streams.append(self.frames)

    def process(self, hop, active):
        pair = np.vstack((self.previous, hop))
        out = super().process(hop, active)
        x, y = np.fft.rfft(pair.T*WINDOW)[:, MID]
        power = .5*(np.vdot(x, x).real+np.vdot(y, y).real)
        values = (PHASE @ (x*y.conj())).real/max(power, 1e-15)
        index = int(np.argmax(values))
        if active and abs(values[index]-self.corr[-1]) > 1e-12:
            raise ValueError("correlation mismatch")
        self.frames.append((index-2 if power else None, round(float(values[index]), 6),
                            int(active), int(not self.band[MID].any())))
        return out


def audit():
    Track.streams.clear()
    rows = evaluate(Track, False)
    control = json.loads(REFERENCE.with_name("FE_F10_24.results.json").read_text())["H"]
    if rows != control or len(Track.streams) != 52:
        raise ValueError("H control changed")
    data = []
    for i, row in enumerate(rows):
        trials = [dict(kind="motion")]+row["trials"]
        for j, trial in enumerate(trials):
            frames = Track.streams[13*i+j]
            if len(frames) != 101:
                raise ValueError("missing frames")
            lags = [lag for lag, _, active, _ in frames if active]
            mask = [f[-1] for f in frames]
            counts = Counter(lags)
            data.append(dict(case=row["case"], start=row["start"], trial=trial,
                             first=mask.index(1) if any(mask) else None, protected=sum(mask),
                             exits=sum(a>b for a, b in zip(mask, mask[1:])),
                             switches=sum(a != b for a, b in zip(lags, lags[1:])),
                             lags=dict(counts), frames=frames))
    return data


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(audit(), allow_nan=False))
