"""FE-F10-38-V. Validate the fixed cap without selecting on the external material."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from feasibility import ROOT, checked
from injection import sources
from phase_transfer import capture, clips
from power_analysis import candidate, limit


def run(program, ami, p808, paths):
    parent = checked("33", (ROOT/"FE_F10_33.results.json").read_bytes())["validation"]["rows"]
    results = {}
    for n, expected in [(19, "12cf4e58ee30f849f5c265e29e50961847640d3ff526f17b3082732fc990478d"),
                        (37, "126c01fe235beb7a3f56112c978ff08a341530c38896145903707048ed5444eb")]:
        data = (ROOT/f"FE_F10_{n}.results.json").read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("validation drift")
        results[n] = json.loads(data)
    def key(row):
        return row["source"], row["peak"], row["backend"], row["profile"]

    controls = {key(row): row for row in parent+results[19]["speech"]["ami"]}
    deltas = {(r["clip_sha256"], r["peak"], r["backend"], r["profile"]): r
              for r in results[37]["evaluation"]["rows"] if not r["delay"]}
    items = [(name, name, x) for name, x in sources(p808)]
    items.extend((info["meeting"]+"."+info["agent"], info["sha256"], x) for info, x in clips(ami))
    rows = []
    for name, code, clip in items:
        for peak in (750, 3000):
            near = np.rint(peak*clip)
            x = near[:-160]/32768
            energy = np.sum(x*x)

            def score(signal):
                y = signal[201:, :160].astype(float).ravel()
                return np.array([np.sum(x*y), np.sum((x-y)**2)])/energy

            for path, backend in zip(paths, ("MDF", "NLMS")):
                for profile in ("call", "assistant"):
                    prior = controls.pop((name, peak, backend, profile))
                    frames = capture(path, profile, np.pad(near, (32000, 0)))
                    normal = frames[:, 323:]
                    raw, count = candidate(path, frames[:, :323].tobytes())
                    base = score(normal)
                    change = score(raw)-base
                    names = ("projection", "relative_error")
                    if name == code:
                        expected = [prior["candidate"][k]-prior["normal"][k] for k in names]
                        capped = prior["capped"]
                    else:
                        old = deltas.pop((code, peak, backend, profile))
                        expected = [old["projection_delta"], old["error_delta"]]
                        capped = old["capped"]
                    if (count != capped or max(abs(expected-change)) > 1e-10 or
                            max(abs(base-[prior["normal"][k] for k in names])) > 1e-10 or
                            frames[200:, 2].sum() != prior["dt_frames"]):
                        raise ValueError("parent mismatch")
                    out, limited = limit(program, normal, raw[:, :160])
                    dp, de = score(out)-base
                    rows.append(dict(corpus="P808" if code == name else "AMI", clip=code, peak=peak,
                                     backend=backend, profile=profile, limited_frames=limited,
                                     projection_delta=dp, error_delta=de))
    if controls or deltas or len(rows) != 112:
        raise ValueError("incomplete evaluation")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=5, type=Path, help="program AMI P808 MDF33 NLMS33")
    p, a, m, *builds = parser.parse_args().paths
    print(json.dumps(run(p, a, m, builds), allow_nan=False))
