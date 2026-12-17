"""FE-F10-502 differential check, synthetic development data only."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from .f10_common_replay import cases, digest
from .f10_joined import delayed, front, transitions
from .f10_stationary import extra


def samples():
    for seed in (493, 494):
        for name, mic, ref, _ in extra(seed):
            yield f"{seed}-{name}", front(mic, ref), ref, None, mic
    for seed in (498, 499):
        mic, ref, _ = transitions(seed)
        yield str(seed), front(mic, ref), ref, None, mic
    for seed in (484, 485):
        for name, mic, ref, _ in cases(seed):
            if name in ("noise", "clean"):
                yield f"{seed}-{name}", front(mic, ref), ref, None, mic
    zero = np.zeros(128*256, "<i2")
    yield "zero", zero, zero, None, None
    yield "full-scale", np.tile(np.array([-32768, 32767], "<i2"), len(zero)//2), zero, None, None
    rng = np.random.default_rng(502)
    signal = rng.integers(-4096, 4096, len(zero), dtype=np.int16)
    ref = zero.copy()
    ref[9900:12000] = 1
    yield "render-switch", signal, ref, None, None


def development_samples(path, learned=False, fade=False, smooth=False, spatial=False):
    from .f10_band_guard import development
    from .f10_common_replay import FS, pcm
    from .f10_causal_fit import output_pcm
    from .f10_onset_eval import verify
    from .f10_sparse_replay import spectral

    folder = Path(__file__).resolve().parents[2]/"docs/research/frontend-evolution-v1"
    record = folder/"FE_F10_510.results.json"
    verify(record, "62d5cc6b9e2b19d66b5beeb8057022db1b749a21529d34356296430ffc2c4203")
    if learned:
        record = folder/"FE_F10_512.results.json"
        verify(record, "9eb6172078caddf9351c8d2cb1f9300508ce62e4228ea6989e0e59d0c28b89a4")
    if fade:
        record = folder/"FE_F10_522.results.json"
        verify(record, "c9f5485fb4668ce6169a8d937d4d22c4d8019082ef2167ccb51a7b1bf5ddfe13")
    if smooth:
        record = folder/"FE_F10_528.results.json"
        verify(record, "801bc7f23f5a637843d30418ec67dacf136c87fc2957887e158835e6da64faa3")
    if spatial:
        record = folder/"FE_F10_533.results.json"
        verify(record, "6189a070b90ce0a353fb5d2cb3b552dff19a7e55e78988a771a2a20df66c47e6")
    rows = json.loads(record.read_bytes())["rows"]
    if len(rows) != 160:
        raise ValueError("coverage")
    clips = dict(development(path, folder))
    backgrounds = {seed: next(extra(seed))[1] for seed in (493, 494)}
    for i, row in enumerate(rows):
        speech = clips[row["clip"]]
        n = ((3*FS+len(speech)+255)//256+2)*256
        mic = backgrounds[row["seed"]][:n].astype(float)
        mic[3*FS:3*FS+len(speech)] += row["peak"]*speech[:, None]
        mic = pcm(mic)
        if digest(mic.tobytes()) != row["input"]:
            raise ValueError("input")
        x = output_pcm(spectral(mic.astype(float)))
        yield f"train-{i}", x, np.zeros(n, "<i2"), row["metrics"]["sha256"], mic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("build", "qemu", "result"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--fe510-training", type=Path)
    parser.add_argument("--fe512", type=Path)
    parser.add_argument("--fe522", action="store_true")
    parser.add_argument("--fe528", action="store_true")
    parser.add_argument("--fe533", action="store_true")
    args = parser.parse_args()
    if args.fe533 and not args.fe528:
        parser.error("--fe533 requires --fe528")
    if args.fe528 and not args.fe522:
        parser.error("--fe528 requires --fe522")
    if args.fe522 and not args.fe512:
        parser.error("--fe522 requires --fe512")
    runs = {"host": [args.build/"gain"], "san": [args.build/"gain-san"],
            "arm": [args.qemu, args.build/"gain-arm"]}
    data = list(samples())
    trigger = None
    if args.fe512:
        from .f10_learned_guard import detector
        from .f10_onset_eval import verify
        if not args.fe510_training:
            parser.error("--fe512 requires --fe510-training")
        verify(args.fe512, "9257485cc45d07521b77d30069c4b05b158524b5ab4644b321242704a26587d9")
        model = json.loads(args.fe512.read_bytes())["model"]
        trigger = detector(model)
    if args.fe510_training:
        from .f10_dual_window import dual
        data.extend(development_samples(args.fe510_training, bool(args.fe512), args.fe522,
                                        args.fe528, args.fe533))
    if args.fe533:
        data = [(k, x, ref, sha, pair if pair is not None else np.column_stack((x, x)))
                for k, x, ref, sha, pair in data]
    expected_by_case = {}
    for name, x, ref, sha, pair in data:
        if args.fe533:
            from .f10_spatial_mix import process
            expected = process(x, ref, pair, model)
        elif args.fe522:
            from .f10_temporal_guard import brief, smooth_mix
            expected = brief(x, ref, model, blend=True, fade=True,
                             mixer=smooth_mix if args.fe528 else None)
        else:
            expected = dual(x, ref, immediate=True, trigger=trigger) if args.fe510_training else delayed(x, ref)
        if sha and digest(expected[256:].tobytes()) != sha:
            raise ValueError("development output drift")
        expected_by_case[name] = expected
    results = {}
    for label, cmd in runs.items():
        for n in ((1, 1023, 1025, 2047, 2049) if args.fe533 else (1, 1023, 1025)):
            bad = subprocess.run(cmd, input=bytes(n), capture_output=True, timeout=60)
            if bad.returncode != 2:
                raise ValueError("truncated frame accepted or crashed")
        rows = []
        for name, x, ref, _, pair in data:
            channels = (x, ref, *pair.T) if args.fe533 else (x, ref)
            payload = np.column_stack([ch.reshape(-1, 256) for ch in channels]).astype("<i2").tobytes()
            expected = expected_by_case[name]
            first = subprocess.run(cmd, input=payload, capture_output=True, timeout=60, check=True)
            if label == "host":
                repeated = subprocess.run(cmd, input=payload, capture_output=True, timeout=60, check=True)
                if repeated.stdout != first.stdout:
                    raise ValueError("repeat drift")
            actual = np.frombuffer(first.stdout, "<i2")
            if len(actual) != len(x) or np.any(actual[:256]):
                raise ValueError("delay or length")
            state = int(first.stderr.decode().strip().split("state=")[1])
            diff = abs(actual.astype(int)-expected)
            rows.append(dict(case=name, input=digest(payload), output=digest(first.stdout),
                             reference=digest(expected.tobytes()), samples=len(actual),
                             max_error=int(diff.max()), different=int(np.count_nonzero(diff)),
                             state=state))
        results[label] = dict(rows=rows, binary=digest(cmd[-1].read_bytes()))
    passed = all(r["max_error"] <= 1 and r["state"] <= 48*1024
                 for result in results.values() for r in result["rows"])
    args.result.write_text(json.dumps(dict(passed=passed, runs=results), indent=2)+"\n")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
