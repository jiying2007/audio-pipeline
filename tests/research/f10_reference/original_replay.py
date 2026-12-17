"""FE-F10-100: original lag-zero and explicit inactive bypass with #90 C."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from continuous_motion import digest, drop, evidence, fixtures, score


def run(programs):
    training = evidence("82.results", "79480dda3ffc2e2b2f22970ebc919f61323b66907a7ce9a9becc5c32642872fb")["development"]
    prior = evidence("90.results", "9d23a98eb0c50a3357aaa776c17dc943de34c68d0dfdde68abf382d8a5262f64")["single"]
    rows = []
    for k, start, noise, flags, quiet, original, _ in fixtures():
        if start != 5:
            continue
        cal = next(x for x in training["drops"] if x["case"] == k)
        header = quiet.astype("=f4").tobytes()+np.array([cal["mid"], cal["high"]], dtype="=f8").tobytes()

        def process(pair, active):
            hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(101, 320)
            payload = header+b"".join(bytes([int(a)])+x.tobytes() for a, x in zip(active, hops))
            raw = None
            for exe in programs:
                p = subprocess.run([exe], input=payload, check=True, capture_output=True, timeout=30)
                if p.stderr or (raw is not None and p.stdout != raw):
                    raise ValueError("binary drift")
                raw = p.stdout
            y = np.frombuffer(raw, dtype="=f4").reshape(101, 161)
            if not np.isfinite(y).all() or not np.isin(y[:, 160], [0, 1, 2]).all():
                raise ValueError("output")
            if not active.any() and (y[0].any() or y[:, 160].any()
                                     or not np.array_equal(y[1:, :160].ravel(), pair[:, 0])):
                raise ValueError("bypass")
            return y[1:, :160].astype(float).ravel()

        process(noise, np.zeros_like(flags))
        d = drop(noise, process(noise, flags))
        if d != next(r["drop"][1] for r in prior["drops"] if r["case"] == k):
            raise ValueError("motion")
        speech = []
        for scale in (1., .5):
            v = original*scale
            pair = noise+v[:, None]
            key = digest(pair.astype("<f8"))
            ref = next(r for r in prior["rows"] if r["sha256"] == key)
            process(pair, np.zeros_like(flags))
            delta = score(process(pair, flags), v)-score(pair[:, 0], v)
            if delta != ref["delta"][1]:
                raise ValueError("speech")
            speech.append(dict(scale=scale, sha256=key, delta=delta))
        rows.append(dict(case=k, drop=d, speech=speech, bypass=3))
    if len(rows) != 2:
        raise ValueError("coverage")
    return dict(rows=rows, met=all(min(r["drop"]) >= 3 and
                all(x["delta"] >= -.3 for x in r["speech"]) for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("programs", type=Path, nargs=2)
    print(json.dumps(run(parser.parse_args().programs), allow_nan=False))
