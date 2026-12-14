"""F10 TRACK-09 and POWER-09 with frozen development controls."""
import argparse
import json
from pathlib import Path

import freeze
import motor
from stress import REFERENCE


def experiment(mdf, nlms, mcra, tenth=False, residual=False):
    old = json.loads(REFERENCE.read_text(encoding="utf-8"))
    tracks = {}
    for backend, folder in (("mdf", mdf), ("nlms", nlms)):
        candidate = "residual" if residual else ("joint" if tenth else "track")
        result = freeze.experiment(folder, mcra, track=not (tenth or residual),
                                   joint=tenth, residual=residual)
        rows = []
        for row in result["rows"]:
            metrics = row["metrics"].pop(candidate)
            rows.append(dict(profile=row["profile"], scene=row["scene"], metrics=metrics))
        met = result["meets_local_targets"].pop(candidate)
        if result != old["freeze"][backend]:
            raise ValueError("FREEZE-06 changed: " + backend)
        tracks[backend] = dict(met=met, rows=rows)
    if residual:
        return dict(residual=tracks)
    if list(motor.experiment()) != old["motion"]:
        raise ValueError("MOTION-06 changed")
    if tenth:
        return dict(joint=tracks, space=list(motor.experiment(spatial=True)))
    return dict(track=tracks, power=list(motor.experiment(subtract=True)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("mdf", "nlms", "mcra"):
        parser.add_argument(name, type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--tenth", action="store_true")
    modes.add_argument("--residual", action="store_true")
    args = parser.parse_args()
    result = experiment(args.mdf, args.nlms, args.mcra, args.tenth, args.residual)
    print(json.dumps(result, allow_nan=False, sort_keys=True))
