"""Host checks for the offline F10 probes. Use an NLMS/EMA and an MCRA build."""
import argparse
from pathlib import Path
import struct
import subprocess

from freeze import experiment
from recovery import trace


def check(build, mcra, ninth=False, tenth=False):
    def expect(code, exe, *args, data=b""):
        p = subprocess.run([str(exe), *args], input=data, capture_output=True, timeout=45)
        if p.returncode != code or p.stderr:
            raise ValueError((exe, args, p.returncode, p.stderr[-200:]))

    replay = build / "f10_replay"
    frame = struct.pack("=f", 0.2) + bytes(322*4)
    expect(1, replay, "unknown")
    expect(1, mcra / "f10_replay", "band")
    expect(3, replay, "normal", data=frame[:-1])
    expect(4, replay, "normal", data=bytes(323*4))
    expect(4, replay, "normal", data=frame[:-4] + struct.pack("=f", float("nan")))
    expect(6, replay, "normal", data=frame*400 + b"x")
    expect(3, build / "f10_fixed", "assistant")
    expect(6, build / "f10_fixed", "call", data=bytes(400*640+1))
    expect(1, build / "f10_gap", "pause", "4")
    if ninth or tenth:
        from history import LENGTHS, checked
        from freeze import fixed, probe

        expect(1, mcra / "f10_replay", "track")
        expect(3, build / "f10_history", "pause", "1")
        for length in LENGTHS:
            checked(build, bytes(400*640), "pause", length)
        data, _, _ = fixed(build, "call", "weak")
        probe(replay, "track", data, 417)
        if tenth:
            import numpy as np
            from motor import training_signal

            expect(1, mcra / "f10_replay", "joint")
            for variant in ("weighted", "limited"):
                expect(3, build / ("f10_" + variant), "pause", "1")
                for length in LENGTHS:
                    checked(build, bytes(400*640), "pause", length, variant)
            if training_signal(np.ones((160, 2)), True).any():
                raise ValueError("common mode not cancelled")
            # Exercise both branches independently of activity detector recall.
            frames = np.frombuffer(data, np.float32).reshape(400, 323).copy()
            for flag, reference in ((0, "normal"), (1, "posterior")):
                frames[:, 2] = flag
                payload = frames.tobytes()
                result = probe(replay, "joint", payload, 417)
                if not np.array_equal(result, probe(replay, reference, payload, 417)):
                    raise ValueError("joint gate mismatch")
                if flag and np.array_equal(result, probe(replay, "normal", payload, 417)):
                    raise ValueError("inactive positive control")
    try:
        experiment(build, build)
    except ValueError as exc:
        if "expected MCRA" not in str(exc):
            raise
    else:
        raise ValueError("accepted two EMA builds")
    for cadence in (False, True):
        y, stats = trace(build, "pause", bytes(400*640), cadence, 1)
        if y.any() or stats[:, :3].any():
            raise ValueError("silent input generated output or state")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("mcra", type=Path)
    parser.add_argument("--ninth", action="store_true")
    parser.add_argument("--tenth", action="store_true")
    args = parser.parse_args()
    check(args.build.resolve(), args.mcra.resolve(), args.ninth, args.tenth)
    print("F10 probe checks passed")
