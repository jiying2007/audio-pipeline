"""FE-530. Ordered residual power increments on synthetic background only."""
import argparse
import json
from pathlib import Path

import numpy as np

from .f10_causal_fit import output_pcm
from .f10_common_replay import FS, db, pcm, power
from .f10_dual_window import dual
from .f10_learned_guard import detector
from .f10_onset_eval import verify
from .f10_sparse_replay import spectral
from .f10_stationary import extra
from .f10_temporal_guard import BASE, MODEL, brief, smooth_mix

SMOOTH = "801bc7f23f5a637843d30418ec67dacf136c87fc2957887e158835e6da64faa3"


def locked(folder, label, sha):
    path = folder/f"FE_F10_{label}.results.json"
    verify(path, sha)
    return json.loads(path.read_bytes())


def analyse(folder):
    model = locked(folder, "512model", MODEL)["model"]
    records = [locked(folder, label, sha)["rows"] for label, sha in
               (("512", BASE), ("528", SMOOTH))]
    rows = []
    for seed in (493, 494):
        mic = pcm(next(extra(seed))[1][:3*FS//256*256])
        y = output_pcm(spectral(mic.astype(float)))
        ref = np.zeros_like(y)
        region = slice(FS+512, 2*FS+512)
        scores = []

        def trace(score, threshold):
            scores.append(float(score))
            return bool(score > threshold)

        strong = dual(y, ref, immediate=True, trigger=detector(model, decision=trace))
        protected = brief(y, ref, model, fade=True)
        mixed = brief(y, ref, model, blend=True, fade=True, mixer=smooth_mix)
        levels = [power(z[region].astype(float)) for z in (strong, protected, mixed)]
        for group, level in zip(records, (levels[0], levels[-1])):
            expected = [r["metrics"]["noise"] for r in group if r["seed"] == seed]
            if len(expected) != 80 or any(abs(db(level)-v) > 1e-9 for v in expected):
                raise ValueError("background mismatch")
        weak = [i for i, value in enumerate(scores, 33)
                if 0 < value <= model["threshold"] and
                i*256 < region.stop and (i+5)*256 > region.start]
        rows.append(dict(seed=seed, weak_hops=weak, levels_db=list(map(db, levels)),
                         ordered_share=(np.diff([0., *levels])/levels[-1]).tolist()))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    data = analyse(args.folder)
    args.result.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
