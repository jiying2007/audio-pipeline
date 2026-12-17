"""Repeat F10 research checks without interpreting rejected candidates as passes."""
import argparse
from pathlib import Path
import subprocess

import numpy as np

from isolate import factorial, gap_test, monitor, run, signals
from transfer import contrast, ns_floor, recorded_gap, speeds, wheel_reports


def require(condition, message):
    if not condition:
        raise ValueError(message)


def invalid(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise ValueError(f"{function.__name__} accepted invalid input")


def controls():
    reports = np.array([[100, 90, -240, 240]])
    speed = speeds(reports, np.array([99, 100, 400090, 400091]))
    require(np.isnan(speed[[0, 3]]).all() and (speed[1:3] == 240).all(), "report timing")
    require(np.isnan(speeds(wheel_reports([]), np.array([1]))).all(), "missing report")
    for key in ("motor_left_native_rpm", "motor_right_native_rpm", "motor_report_age_us"):
        invalid(wheel_reports, [{"event": key}])
    invalid(contrast, np.zeros(16000), 240)
    invalid(contrast, np.ones(16000), np.nan)
    t = np.arange(16000) / 16000
    require(contrast(np.sin(2*np.pi*320*t), 240) > 3, "integer order")
    require(contrast(np.sin(2*np.pi*322*t), 240) < -3, "half order")
    invalid(run, None, [], np.zeros(1), np.zeros(1), np.int16)
    invalid(run, None, [], np.full(64000, 32768), np.zeros(64000), np.int16)
    voice, render, _ = signals("double")
    interference, other, _ = signals("interference")
    require(np.array_equal(voice, interference) and np.array_equal(render, other),
            "identical observation control")
    rates = monitor()
    require(rates["double"] == rates["interference"], "label leakage")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("--qemu")
    parser.add_argument("--sysroot")
    parser.add_argument("--recorded", action="store_true")
    args = parser.parse_args()
    if bool(args.qemu) != bool(args.sysroot):
        parser.error("QEMU and sysroot must be provided together")
    prefix = [args.qemu, "-cpu", "cortex-a7", "-L", args.sysroot] if args.qemu else []
    stages = prefix + [str(args.build / "f10_stages")]
    gap = prefix + [str(args.build / "f10_gap")]
    controls()
    for probe, mode, trailing in ((stages, ["call", "flat"], 7), (gap, ["pause", "3"], 6)):
        for size, code in ((1, 3), (256001, trailing)):
            result = subprocess.run([*probe, *mode], input=bytes(size), timeout=45,
                                    stdout=subprocess.DEVNULL)
            require(result.returncode == code, f"{mode}, {size} bytes: {result.returncode} != {code}")
    stage_rows = list(factorial(stages))
    recovery = list(gap_test(gap))
    floors = list(ns_floor(stages))
    require(len(stage_rows) == 6 and len(recovery) == 15 and len(floors) == 6,
            "incomplete matrix")
    print("unity max", max(row["unity_error"] for row in stage_rows))
    print("synthetic recovery dB", [round(r["recovery_db"], 3) for r in recovery])
    print("floor per-case tests", [r["met"] for r in floors])
    if args.recorded:
        real = list(recorded_gap(gap))
        require(len(real) == 8, "incomplete recorded matrix")
        print("recorded deviation dB", [round(r["delta_db"], 3)
                                        if r["delta_db"] is not None else None for r in real])


if __name__ == "__main__":
    main()
