"""FE-F10-264. Decompose sparse development controls without fitting."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_carrier import carriers
from f10_fraction_guard import compare, errors, evidence, measure, packed, pinned, run, signals


def analyze(y, pure, target):
    normal, old, new = [measure(v, target, 0, 1) for v in y]
    mixed = errors(new, old)
    paired = errors(*[measure(v-pure, target, 0, 1) for v in y[:0:-1]])
    windows = []
    for j, (start, end) in enumerate(((200, 210), (300, 399))):
        x = target[start*160:end*160].reshape(-1, 160)/32768
        a, b = y[1:, start+1:end+1]
        ref = pure[start+1:end+1]
        denom = np.sum(x*x)
        if not denom:
            raise ValueError("empty window")
        mix = np.sum((b-x)**2-(a-x)**2, axis=1)/denom
        cross = -2*np.sum((b-a)*ref, axis=1)/denom
        diff = mix+cross
        if not np.allclose([mix.sum(), diff.sum()], [mixed[j], paired[j]], rtol=0, atol=1e-8):
            raise ValueError("decomposition")
        silent = ~np.any(x, axis=1)
        quiet, voiced = diff[silent].sum(), diff[~silent].sum()
        changed = np.flatnonzero(np.any(a != b, axis=1))
        windows.append(dict(mixed=mixed[j], paired=paired[j], cross=cross.sum(),
                            quiet=quiet, voiced=voiced,
                            reversal=bool(mixed[j] <= 0 < paired[j]),
                            witness=bool(mixed[j] <= 0 < paired[j] and quiet > max(0, -voiced)),
                            frames=[[int(start+i), mix[i], cross[i], diff[i]] for i in changed]))
    return dict(before=compare("weak", normal, old), after=compare("weak", normal, new),
                windows=windows)


def evaluate(parent, root, san, dry_run):
    pinned(parent, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    pinned(root, san, evidence("260.results", "a0d69bd674b9db5cc8bf4a1420f7b086efd0c61d5820c5cad41b5773a45d128e"))
    if dry_run:
        return dict(views=24, controls=4)
    rows = []
    for backend in ("mdf", "nlms"):
        paths = [folder/(backend+("san" if san else ""))/"f10_stream" for folder in (parent, root)]
        for scene in ("echo", "jump"):
            echo, ref, _ = signals(scene)

            def capture(x):
                data = packed(echo+x, ref)
                a, b = [run(path, "call", data) for path in paths]
                if (not np.array_equal(a["audio"][:, :3], b["audio"][:, :3])
                        or not np.array_equal(a["shadow"], b["shadow"])):
                    raise ValueError("upstream")
                return np.stack([a["audio"][:, 0], a["audio"][:, 3], b["audio"][:, 3]]).astype(float)

            control = capture(np.zeros_like(echo))
            if not np.array_equal(control[1], control[2]):
                raise ValueError("different echo")
            for length in (1, 3, 8):
                for sign in (-1, 1):
                    x = sign*carriers()["harmonic"]
                    x[160*(200+length):160*210] = 0
                    x[160*(300+length):] = 0
                    y = capture(x)
                    if not np.array_equal(y[:, :200], control[:, :200]):
                        raise ValueError("prefix")
                    rows.append(dict(backend=backend, scene=scene, length=length, sign=sign,
                                     **analyze(y, control[1], x)))
    return dict(met=any(w["witness"] for r in rows for w in r["windows"]), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
