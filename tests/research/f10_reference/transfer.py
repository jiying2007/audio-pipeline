"""F10 local development transfer. Emit metrics and hashes only."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from isolate import run, signals
from rpm import RATE, manifests, source


def cases(numbers):
    records, stages = manifests()
    for number in numbers:
        case = records["cases"][number - 1]
        old = stages["cases"][number - 1]
        if number != case["case"] or number != old["case"]:
            raise ValueError("case mismatch")
        yield case, *source(case, old)


def read_rows(folder, name):
    with (folder / name).open(newline="", encoding="utf8") as f:
        return list(csv.DictReader(f))


def wheel_reports(rows):
    keys = ["motor_left_native_rpm", "motor_right_native_rpm", "motor_report_age_us"]
    reports = []
    consumed = 0
    for i, row in enumerate(rows):
        if i < consumed:
            continue
        if row["event"] in keys[1:]:
            raise ValueError("orphan wheel feedback")
        if row["event"] != keys[0]:
            continue
        group = rows[i:i + 3]
        if [r["event"] for r in group] != keys:
            raise ValueError("incomplete wheel feedback")
        times = [int(r["mono_us"]) for r in group]
        l_rpm, r_rpm, age = [int(r["value"]) for r in group]
        if times != sorted(times) or age < 0 or (reports and times[-1] < reports[-1][0]):
            raise ValueError("invalid wheel timing")
        reports.append((times[-1], times[-1] - age, l_rpm, r_rpm))
        consumed = i + 3
    return np.array(reports, dtype=np.int64).reshape(-1, 4)


def speeds(reports, times):
    result = np.full((len(times), 2), np.nan)
    if len(reports):
        latest = np.searchsorted(reports[:, 0], times, side="right") - 1
        age = times - reports[latest, 1]
        valid = (latest >= 0) & (age >= 0) & (age <= 400000)
        result[valid] = np.abs(reports[latest[valid], 2:])
    return result


def contrast(x, rpm):
    if len(x) != RATE or not np.isfinite(rpm) or rpm <= 0:
        raise ValueError("invalid order measurement")
    rotation = rpm / 60
    order = np.arange(np.ceil(80 / rotation), np.floor(1000 / rotation - 0.5) + 1)
    # Equal number of aligned and half-order probes, sampled on a 1/16 Hz grid.
    power = abs(np.fft.rfft(x * np.hanning(len(x)), n=16 * RATE))**2
    bins = np.rint((order[:, None] + [0, 0.5]) * rotation * 16).astype(int)
    on, off = power[bins].sum(axis=0)
    if min(on, off) <= 0:
        raise ValueError("unobservable order contrast")
    return 10 * np.log10(on / off)


def motion():
    for case, folder, mic, _ in cases((5, 6, 13, 14)):
        command = abs(int(json.loads((folder / "session.json").read_text())["forward_rpm"]))
        if command not in (240, 480):
            raise ValueError("unsupported RPM")
        rows = [r for r in read_rows(folder, "frames.csv") if r["stage"] == "0"]
        ticks = np.array([int(r["mono_us"]) for r in rows])
        offsets = np.array([int(r["file_sample_offset"]) for r in rows])
        if not len(rows) or np.any(np.diff(ticks) < 0) or np.any(np.diff(offsets) <= 0):
            raise ValueError("non-monotonic capture")
        sizes = np.array([int(r["samples"]) for r in rows])
        if (offsets[0] != 0 or min(sizes) <= 0 or np.any(np.diff(offsets) != sizes[:-1])
                or offsets[-1] + sizes[-1] < len(mic)):
            raise ValueError("incomplete capture clock")
        origin = np.min(ticks - offsets * 1e6 / RATE)
        a, b = case["window_sec"]
        wheel = speeds(wheel_reports(read_rows(folder, "events.csv")),
                       origin + np.arange(a * 10, b * 10) * 100000)
        moving = np.min(wheel, axis=1) >= command / 2
        stopped = np.max(wheel, axis=1) <= command / 10
        unknown = np.isnan(wheel).any(axis=1)
        windows = []
        if case["scene"] == "motion":
            for j in range(b - a):
                segment = slice(j * 10, (j + 1) * 10)
                if not moving[segment].all():
                    windows.append(None)
                    continue
                rpm = wheel[segment].mean()
                x = mic[(a + j) * RATE:(a + j + 1) * RATE, 0]
                windows.append(dict(mean_rpm=rpm, contrast_db=contrast(x, rpm)))
        yield dict(case=case["case"], command=command, moving=int(sum(moving)),
                   stopped=int(sum(stopped)), unknown=int(sum(unknown)),
                   transition=int(sum(~(moving | stopped | unknown))), windows=windows)


def recorded_gap(program):
    for case, _, mic, render in cases((3, 4, 7, 8, 11, 12, 15, 16)):
        start = int((case["window_sec"][0] - 0.5) * RATE)
        sample = slice(start, start + 4 * RATE)
        errors = []
        for arm in ("intact", "zero", "pause"):
            y = run(program, [arm, "10"], mic[sample, 0], render[sample], np.float32)
            if arm == "intact":
                intact = y
                continue
            if not np.array_equal(y[:32000], intact[:32000]):
                raise ValueError("gap prefix mismatch")
            errors.append(np.mean((y[33600:41600] - intact[33600:41600])**2))
        ratio = 10 * np.log10(errors[1] / errors[0]) if min(errors) > 0 else None
        yield dict(case=case["case"], zero=errors[0], pause=errors[1], delta_db=ratio)


def ns_floor(program):
    for profile in ("call", "assistant"):
        for scene in ("double", "weak", "echo"):
            mic, render, near = signals(scene)
            x = near[32000:-160]
            a, b = (run(program, [profile, arm], mic, render, np.int16)[32160:]
                    for arm in ("3", "floor35"))
            if scene == "echo":
                delta = 10 * np.log10(np.sum(b*b) / np.sum(a*a))
                ok = delta <= 0.3
            elif scene == "weak":
                delta = np.sum((b-a) * x) / np.sum(x*x)
                ok = delta >= 0.03
            else:
                delta = np.sum((b-x)**2 - (a-x)**2) / np.sum(x*x)
                ok = delta <= 0
            yield dict(profile=profile, scene=scene, delta=delta, met=bool(ok))


def paired(program):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        for case, _, mic, render in cases(range(1, 17)):
            (tmp / "mic").write_bytes(mic.tobytes())
            (tmp / "render").write_bytes(render.tobytes())
            for profile in ("call", "assistant"):
                trace, output = tmp / "trace", tmp / "out"
                subprocess.run([str(program), "--profile", profile, "--sample-rate", "16000",
                                "--mic-channels", "2", "--metrics-jsonl", str(trace),
                                str(tmp / "mic"), str(tmp / "render"), str(output)],
                               check=True, timeout=45, stdout=subprocess.DEVNULL)
                rows = [json.loads(s) for s in trace.read_text().splitlines()]
                delay, = {r["algorithmic_latency_ms"] for r in rows}
                raw = output.read_bytes()
                if len(raw) != 2 * len(render) or len(rows) * 160 != len(render):
                    raise ValueError("incomplete replay")
                a, b = case["window_sec"]
                s = np.frombuffer(raw, "<i2")[a*RATE+16*delay:b*RATE+16*delay].astype(float)
                if len(s) != (b-a) * RATE:
                    raise ValueError("truncated window")
                yield dict(case=case["case"], profile=profile, delay_ms=delay,
                           sha256=hashlib.sha256(raw).hexdigest(),
                           rms_pcm=np.sqrt(np.mean(s*s)), rails=int(sum((s == -32768) | (s == 32767))),
                           valid_frames=sum(r["erle_valid"] for r in rows[a*100:b*100]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("experiment", choices=("motion", "gap", "ns", "paired"))
    parser.add_argument("program", nargs="?", type=Path)
    args = parser.parse_args()
    if args.experiment == "motion":
        rows = list(motion())
        windows = [w for row in rows for w in row["windows"]]
        met = len(windows) == 4 and all(w and w["contrast_db"] >= 3 for w in windows)
    else:
        if not args.program:
            parser.error("processor path required")
        func = dict(gap=recorded_gap, ns=ns_floor, paired=paired)[args.experiment]
        rows = list(func(args.program.resolve()))
        if args.experiment == "gap":
            values = [row["delta_db"] for row in rows]
            met = None not in values and max(values) <= 0.3 and min(values) <= -1
        elif args.experiment == "ns":
            met = all(r["met"] for r in rows)
        else:
            met = None
    print(json.dumps(dict(rows=rows, meets_local_targets=bool(met) if met is not None else None,
                          processor_sha256=hashlib.sha256(args.program.read_bytes()).hexdigest()
                          if args.program else None), allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
