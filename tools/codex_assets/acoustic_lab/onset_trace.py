"""Attribute onset loss on the four authorized development speakers only."""
import argparse
import json
from pathlib import Path

import numpy as np

from ..f10_band_guard import development
from ..f10_common_replay import FS, digest, pcm
from ..f10_onset_eval import failures, score, verify
from ..f10_stationary import extra
from .echo_verify import execute, packet

ROOT = Path(__file__).resolve().parents[3]
HOP = 256


def trace(build, archive, mode, emulator=None, paired=False):
    folder = ROOT / "docs/research/frontend-evolution-v1"
    source = folder / "FE_F10_506.results.json"
    verify(source, "e628eb2e53474ff7326f23143fc2a289b3f780a923b321ca90000d554a73ba82")
    previous = json.loads(source.read_bytes())["rows"]
    inputs = dict(development(archive, folder))
    backgrounds = {seed: next(extra(seed))[1] for seed in (493, 494)}
    if len(previous) != 160 or len(inputs) != 40:
        raise ValueError("coverage")
    rows, hashes = [], []

    def run(program, data, *args):
        prefix = [emulator] if emulator else []
        result = execute(prefix + [build / program, *args], data)[0]
        return np.frombuffer(result.stdout, "<i2")

    for i, old in enumerate(previous):
        speech = inputs[old["clip"]]
        n = ((3*FS + len(speech) + HOP-1)//HOP + 2)*HOP
        target = np.zeros(n)
        target[3*FS:3*FS+len(speech)] = old["peak"] * speech
        active = np.flatnonzero(abs(target) >= 0.1*old["peak"])
        start, stop = int(active[0]), int(active[-1])+1
        mic = pcm(backgrounds[old["seed"]][:n] + target[:, None])
        if digest(mic.tobytes()) != old["input"]:
            raise ValueError("development input changed")
        render = np.zeros(n, dtype="<i2")
        y = run("enhance_" + mode, packet(mic, render), "partitioned")
        front = run("spectrum_run", mic.astype("<f8").tobytes())
        if len(y) != n or len(front) != n or np.any(y[:2*HOP]) or np.any(front[:HOP]):
            raise ValueError("invalid length or delay")
        fields = [front, render]
        if mode == "spatial":
            fields.extend(mic.T)
        packed = np.column_stack([x.reshape(-1, HOP) for x in fields])
        if not np.array_equal(y, run("guard_run_" + mode, packed.astype("<i2").tobytes())):
            raise ValueError("zero-reference cascade differs from full chain")
        metrics = score(y[HOP:], target, start, stop)
        hashes.append(metrics["sha256"])
        base = old["metrics"]["488"]
        frame_gain = []
        for lo in range(start, min(start + 5*HOP, stop), HOP):
            hi = min(lo+HOP, stop)
            t = target[lo:hi]
            if t @ t == 0:
                frame_gain.append(None)
                continue
            frame_gain.append([float(t @ x[lo:hi] / (t @ t))
                               for x in (mic.mean(axis=1), front[HOP:], y[2*HOP:])])
        rows.append(dict(index=i, peak=old["peak"], failures=failures(base, metrics),
                         onset=[base["onset"], score(front, target, start, stop)["onset"],
                                metrics["onset"]], gain=frame_gain))
        if paired:
            # Nonlinear processing leaves speech/noise interactions in the
            # difference. This diagnostic never participates in failures().
            background = pcm(backgrounds[old["seed"]][:n])
            control = run("enhance_" + mode, packet(background, render), "partitioned")
            if len(control) != n or np.any(control[:2*HOP]):
                raise ValueError("invalid control length or delay")
            difference = y[2*HOP:].astype(float) - control[2*HOP:]
            incremental = {}
            for key, end in (("onset", min(start + 5*HOP, stop)), ("gain", stop)):
                clean = target[start:end]
                power = float(clean @ clean)
                if power <= 0 or end > len(difference):
                    raise ValueError("invalid paired projection window")
                incremental[key] = float(clean @ difference[start:end]) / power
            rows[-1]["paired"] = dict(incremental, control_sha256=digest(control.tobytes()))
    return dict(rows=rows, passed=sum(not r["failures"] for r in rows),
                output_digest=digest("".join(hashes).encode()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--mode", choices=("baseline", "spatial"), default="baseline")
    parser.add_argument("--emulator", type=Path)
    parser.add_argument("--paired", action="store_true",
                        help="also subtract matched background-only output for diagnosis")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not args.dry_run:
        result = trace(args.build, args.archive, args.mode, args.emulator, args.paired)
        print(json.dumps(result, allow_nan=False))
        raise SystemExit(int(result["passed"] != 160))
