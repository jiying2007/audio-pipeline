"""FE-532. Audit two-mic identifiability on the frozen development split."""
import argparse
import json
from pathlib import Path

import numpy as np

from .f10_background_attribution import locked, SMOOTH
from .f10_band_guard import development
from .f10_common_replay import FS, digest, pcm
from .f10_stationary import extra


def ratios(pair):
    left, right = pair.astype(float).reshape(-1, 256, 2).transpose(2, 0, 1)
    return 10*np.log10((1+np.sum((left+right)**2, axis=1)) /
                       (1+np.sum((left-right)**2, axis=1)))


def probe(folder, archive):
    records = locked(folder, "528", SMOOTH)["rows"]
    clips = dict(development(archive, folder))
    result = []
    for seed in (493, 494):
        bg = next(extra(seed))[1].astype(float)
        noise = ratios(bg)[(FS+255)//256:2*FS//256]
        for peak in (4000, 800):
            values = []
            changes = []
            for row in records:
                if (row["seed"], row["peak"]) != (seed, peak):
                    continue
                speech = clips[row["clip"]]
                n = ((3*FS+len(speech)+255)//256+2)*256
                x = bg[:n].copy()
                x[3*FS:3*FS+len(speech)] += peak*speech[:, None]
                pair = pcm(x)
                if digest(pair.tobytes()) != row["input"]:
                    raise ValueError("mixture drift")
                changes.append(int(abs(np.diff(pair.astype(float)-bg[:n], axis=1)).max()))
                start = (3*FS+np.flatnonzero(abs(speech) >= 0.1)[0])//256
                values.extend(ratios(pair)[start:start+5])
            if len(values) != 200:
                raise ValueError("incomplete onset coverage")
            overlap = np.count_nonzero((values >= noise.min()) & (values <= noise.max()))
            result.append(dict(seed=seed, peak=peak, max_side_change=max(changes),
                               background_hops=len(noise), noise_db=[noise.min(), noise.max()],
                               onset_db=[min(values), max(values)], within=int(overlap), hops=len(values)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "archive", "result"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.result.write_text(json.dumps(probe(args.folder, args.archive), indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
