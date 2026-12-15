"""Partitioned research mode vs frozen corrected residuals and ARM replay."""
import argparse
import json
from pathlib import Path

import numpy as np

from .echo_verify import cases, execute, packet
from .residual_report import report


def check(build, arm, emulator):
    raw = report(build, True)
    # The report groups windows by mode, including two gap windows.
    index = {(r["case"], r["start"], r["stop"], r["mode"]): r for r in raw}
    rows = []
    for row in raw:
        if row["mode"] == "corrected":
            rows.extend((row, index[row["case"], row["start"], row["stop"], "partitioned"]))
    if len(rows) != len(index) or len(rows) != len(raw):
        raise ValueError("duplicate or unmatched residual window")
    signals = list(cases())
    ref = signals[2][2]
    late = np.rint(np.pad(ref.astype(float), (1536, 0))[:len(ref)] / 2).astype("<i2")
    signals.append(("late", np.column_stack((late, -late)), ref))
    errors = {}
    pcm = {}
    arm_rows = []
    for name, mic, render in signals:
        data = packet(mic, render)
        cmd = [build / "echo_run", "partitioned"]
        result, _ = execute(cmd, data)
        samples = np.frombuffer(result.stdout, "<f8").reshape(mic.shape)
        if not np.isfinite(samples).all():
            raise ValueError(name)
        if name in ("near", "silence") and not np.array_equal(samples, mic):
            raise ValueError(name)
        short, _ = execute(cmd, data[:14592*6])
        if len(short.stdout) != 14592*16 or short.stdout != result.stdout[:14592*16]:
            raise ValueError("prefix "+name)
        if arm:
            other, _ = execute([emulator, arm / "echo_run", "partitioned"], data)
            alt = np.frombuffer(other.stdout, "<f8").reshape(mic.shape)
            errors[name] = float(np.max(abs(alt-samples)))
            for window in rows[::2]:
                if window["case"] != name:
                    continue
                lo, hi = window["start"], window["stop"]
                x, y = mic[lo:hi].astype(float), alt[lo:hi]
                row = dict(case=name, start=lo, stop=hi)
                if name == "double_talk":
                    near = x-next(m for n,m,_ in signals if n=="dense")[lo:hi]
                    row["near_projection"] = float(np.sum(y*near)/np.sum(near**2))
                    x, y = x-near, y-near
                row["attenuation_db"] = float(10*np.log10((np.sum(x*x)+1)/(np.sum(y*y)+1)))
                arm_rows.append(row)
            pcm[name] = {}
            for mode in ("enhance_baseline", "enhance_spatial"):
                outputs = []
                for prefix in ([build / mode], [emulator, arm / mode]):
                    proc, _ = execute([*prefix, "partitioned"], data)
                    outputs.append(np.frombuffer(proc.stdout, "<i2").astype(int))
                if any(len(x) != len(render) for x in outputs):
                    raise ValueError("PCM length")
                pcm[name][mode] = int(np.max(abs(outputs[0]-outputs[1])))
        if name == "late":
            if arm:
                x = mic[11520:].astype(float)
                arm_rows.append(dict(case=name, start=11520, stop=len(mic),
                    attenuation_db=float(10*np.log10((np.sum(x*x)+1)/(np.sum(alt[11520:]**2)+1)))))
            for mode in ("corrected", "partitioned"):
                proc, _ = execute([build / "echo_run", mode], data)
                y = np.frombuffer(proc.stdout, "<f8").reshape(mic.shape)[11520:]
                x = mic[11520:].astype(float)
                rows.append(dict(case=name, mode=mode, start=11520, stop=len(mic),
                                 attenuation_db=float(10*np.log10((np.sum(x*x)+1)/(np.sum(y*y)+1)))))
    failed = []
    for old, new in zip(rows[::2], rows[1::2]):
        if new["attenuation_db"] < old["attenuation_db"] or (
                abs(1-new.get("near_projection", 1)) > abs(1-old.get("near_projection", 1))):
            failed.append([old["case"], old["start"]])
    if arm:
        if len(rows) != 2*len(arm_rows):
            raise ValueError("missing ARM window")
        index = {(r["case"], r["start"], r["stop"]): r for r in arm_rows}
        if len(index) != len(arm_rows):
            raise ValueError("duplicate ARM window")
        for old in rows[::2]:
            new = index[old["case"], old["start"], old["stop"]]
            if new["attenuation_db"] < old["attenuation_db"] or (
                    abs(1-new.get("near_projection", 1)) > abs(1-old.get("near_projection", 1))):
                failed.append(["ARM",old["case"],old["start"]])
    print(json.dumps(dict(rows=rows, arm_rows=arm_rows, arm_errors=errors, pcm_errors=pcm, below_control=failed), allow_nan=False))
    if (failed or any(x > 0.01 for x in errors.values()) or
            any(x > 1 for modes in pcm.values() for x in modes.values())):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--arm", type=Path)
    parser.add_argument("--emulator", type=Path)
    args = parser.parse_args()
    if bool(args.arm) != bool(args.emulator):
        parser.error("provide --arm and --emulator together")
    check(args.build, args.arm, args.emulator)
