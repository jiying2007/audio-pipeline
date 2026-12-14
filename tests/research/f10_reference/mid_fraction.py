"""FE-F10-70: first-microphone mid-band majority, independent of channel two."""
import argparse
import json
from pathlib import Path

import numpy as np

import sync_guard as bench
from guard_direction import Weighted, evidence, validate
from motion_corr import MID
from online import Spatial, WINDOW


def majority(frame):
    p = abs(np.fft.rfft(frame*WINDOW))**2
    total = 2*p[1:-1].sum()+p[0]+p[-1]
    return 4*p[MID].sum() > total


class MidGuard(Weighted):
    def process(self, hop, active):
        if hop.shape != (160, 2) or not np.isfinite(hop).all():
            raise ValueError("invalid input")
        if active:
            pair = np.vstack((self.previous, hop))
            peak, sign = evidence(pair)
            self.corr.append(peak)
            self.signs.append(sign)
            total = sum(self.corr)
            agreement = abs(sum(self.signs))*np.sqrt(max(0., total/len(self.corr)))
            protect = max(total, agreement) >= self.threshold*len(self.corr)
            self.band[MID] = not (protect or majority(pair[:, 0]))
        else:
            self.corr.clear()
            self.signs.clear()
            self.band[MID] = True
        return Spatial.process(self, hop, active)


def check():
    validate(MidGuard)
    t = np.arange(320)
    for k in (0, 10, 40, 100, 160):
        x = np.cos(2*np.pi*k*t/320)
        if majority(x) != (k == 40):
            raise ValueError("band")
    if majority(np.zeros(320)):
        raise ValueError("silence")
    state = MidGuard(np.zeros(161))
    state.process(np.column_stack((np.cos(2*np.pi*40*t[:160]/320), np.zeros(160))), True)
    if state.band[MID].any():
        raise ValueError("missing second mic")


def run(roots):
    check()
    saved = bench.SyncGuard
    try:
        bench.SyncGuard = MidGuard
        if roots:
            result = bench.evaluate(*roots)
            for row in result["rows"]:
                row["results"]["mid"] = row["results"].pop("sync")
            return result
        result = bench.run()
    finally:
        bench.SyncGuard = saved
    old = bench.array_motion.evidence("69.results", "3041adf83e4c596a265dbd3198b6e58e759954a1a01dba1e1f3d63e216ea8924")["development"]
    for a, b in zip(result["negative"], old["negative"]):
        if any(a[k] != b[k] for k in ("case", "start", "lag", "scale", "w")):
            raise ValueError("noise control drift")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation", type=Path, nargs=2)
    print(json.dumps(run(parser.parse_args().validation), allow_nan=False))
