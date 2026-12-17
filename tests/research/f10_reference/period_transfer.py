"""FE-F10-18. Fixed transfer tests, never used to select detector settings."""
import argparse
import json
from pathlib import Path

import numpy as np

from freeze import compare, measure, probe
from injection import signals, sources
from period import period
from stress import REFERENCE


def render(folder, profile, near, observe=None):
    echo, ref, _ = signals("echo")
    echo[32000:] += near
    pair = np.column_stack((echo.reshape(-1, 160), ref.reshape(-1, 160)))
    if np.max(np.abs(pair)) > 32767:
        raise ValueError("overflow")
    frames = probe(folder/"f10_fixed", profile, pair.astype(np.int16).tobytes(), 483)
    data = frames[:, :323].tobytes()
    program = folder/"f10_replay"
    normal = probe(program, "normal", data, 417)
    if not np.array_equal(normal[:, :160], frames[:, 323:]):
        raise ValueError("replay mismatch")
    yield "normal", normal, int(frames[200:, 2].sum())
    joint = probe(program, "joint", data, 417)
    yield "joint", joint, 0
    for mode in ("filtered", "moving"):
        result, flags = period(program, data, mode)
        if np.any(flags[:200]) or (not flags.any() and not np.array_equal(result, joint)):
            raise ValueError("unexplained candidate difference")
        if observe is not None:
            observe(mode, frames[:, 3:163], flags)
        yield mode, result, int(flags.sum())


def speech(source, folders):
    old = json.loads(REFERENCE.with_name("FE_F10_10.results.json").read_text())
    expected = old["validation_only"]["rows"]
    rows = []
    for name, signal in sources(source):
        for peak in (3000, 750):
            near = np.rint(signal*peak)
            x = near[:-160]/32768
            energy = np.dot(x, x)
            if not energy:
                raise ValueError("no target")
            for backend, folder in folders.items():
                for profile in ("call", "assistant"):
                    row = dict(source=name, peak=peak, backend=backend, profile=profile)
                    for mode, result, count in render(folder, profile, near):
                        y = result[201:, :160].astype(float).ravel()
                        row[mode] = dict(projection=np.dot(x, y)/energy,
                                         relative_error=np.sum((x-y)**2)/energy)
                        if mode == "normal":
                            row["dt_frames"] = count
                        elif mode == "joint":
                            if row != expected[len(rows)]:
                                raise ValueError("P.808 baseline drift")
                        else:
                            row[mode]["extra"] = count
                    rows.append(row)
    if len(rows) != len(expected):
        raise ValueError("missing P.808 cases")
    return rows


def stress(folders):
    t = np.arange(32000)/16000
    rows = []
    for scene, phase in (("240", 240*t), ("480", 480*t), ("down", 500*t-20*t*t)):
        near = np.rint(750*np.sin(2*np.pi*phase))
        target = np.pad(near/32768, (32000, 0))
        # Weight only the auxiliary noise statistic by the new target spectrum.
        padded = np.pad(target, (160, 0))
        window = np.sin(np.pi*(np.arange(320)+.5)/320)
        weights = abs(np.fft.rfft([padded[i:i+320]*window for i in range(0, 64000, 160)], n=512))**2
        if scene != "down":
            target = np.zeros_like(target)
        for backend, folder in folders.items():
            for profile in ("call", "assistant"):
                row = dict(scene=scene, backend=backend, profile=profile)
                for mode, result, count in render(folder, profile, near):
                    metrics = measure(result[:, :160], result[:, 160:], target, weights)
                    if mode in ("moving", "filtered"):
                        metrics.update(extra=count, met=compare("weak" if scene == "down" else "tone",
                                                                row["normal"], metrics))
                    row[mode] = metrics
                rows.append(row)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("source", "mdf", "nlms"):
        parser.add_argument(k, type=Path)
    args = parser.parse_args()
    dirs = {"MDF":args.mdf, "NLMS":args.nlms}
    print(json.dumps(dict(speech=speech(args.source, dirs), stress=stress(dirs)), allow_nan=False))
