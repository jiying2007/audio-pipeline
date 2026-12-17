"""Compare full-chain development replays with a frozen, input-matched reference."""
import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

import numpy as np

from .echo_verify import execute, packet
from ..f10_common_replay import N, align, cases, digest, gate, measure
from ..f10_dual_window import compare as development_views
from ..f10_joined import evaluate


def extended(command, folder):
    def run(_front, render, mic):
        proc, _ = execute(command, packet(mic, render))
        y = np.frombuffer(proc.stdout, "<i2")
        if len(y) != len(render) or np.any(y[:512]):
            raise ValueError("invalid chain output")
        return y

    # Use frozen front-end results only as controls. All candidates receive
    # synchronized raw microphones and the reference, including restart tests.
    with redirect_stdout(sys.stderr):
        return evaluate(folder, run, 256, spatial=True)


def recorded(command, archive, folder):
    impulse = np.zeros(4096, dtype="<i2")
    impulse[1400] = 9000
    signal = packet(np.column_stack((impulse, impulse)), np.zeros_like(impulse))
    output = np.frombuffer(execute(command, signal)[0].stdout, "<i2")
    if output.size != impulse.size or np.argmax(np.abs(output.astype(int))) != 1400 + 512:
        raise ValueError("unexpected impulse delay")

    def run(padded, render, mic):
        # development_views removes the postfilter hop. score() independently
        # removes the spectrum hop. Do not add padding or count either twice.
        if len(padded) != len(mic) or np.any(render):
            raise ValueError("unexpected development window")
        proc, _ = execute(command, packet(mic, render))
        result = np.frombuffer(proc.stdout, "<i2")
        if len(result) != len(mic) or np.any(result[:512]):
            raise ValueError("invalid chain latency or length")
        return result

    data = development_views(archive, folder, run, 256, spatial=True)
    return {"passed": data["passed"], "changes": data["changes"],
            "output_digest": digest("".join(row["metrics"]["sha256"] for row in data["rows"]).encode()),
            "failures": [[i, row["failures"]] for i, row in enumerate(data["rows"])
                         if row["failures"]]}


def compare(command, reference):
    rows = {}
    for seed in (484, 485):
        gain = lag = None
        rows[seed] = {}
        for name, mic, render, speech in cases(seed):
            identity = digest(mic.tobytes() + render.tobytes())
            old = reference[seed][name]
            if identity != old["input"] or old["lag"] != 256:
                raise ValueError(f"unmatched reference {seed}/{name}")
            proc, _ = execute(command, packet(mic, render))
            y = np.frombuffer(proc.stdout, "<i2")
            if y.size != N:
                raise ValueError("incomplete output")
            if name == "clean":
                lag = align(y, speech)
                if lag != 512:
                    raise ValueError(f"unexpected chain delay {lag}")
            row, gain = measure(name, mic, y, speech, lag, gain)
            row.update(input=identity, lag=lag)
            rows[seed][name] = row
    return {"rows": rows, "failures": gate(rows, reference)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--emulator", type=Path)
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument("--extended", action="store_true", help="35 historical synthetic views")
    suite.add_argument("--development", type=Path,
                        help="verified speech archive, four training speakers, index 5 only")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    raw = args.reference.read_bytes()
    if digest(raw) != "9c666884976abd715adc2e82541ec72eccb2bb4e24a3f1b381828d86d34b6ad1":
        parser.error("reference digest mismatch")
    reference = {int(k): v for k, v in json.loads(raw)["rows"]["A"].items()}
    result = {}
    for mode in ("baseline", "spatial"):
        program = args.build / ("enhance_" + mode)
        if not program.is_file():
            parser.error(f"missing {program}")
        if not args.dry_run:
            prefix = [args.emulator] if args.emulator else []
            command = prefix + [program, "partitioned"]
            if args.development:
                result[mode] = recorded(command, args.development, args.reference.parent)
            elif args.extended:
                result[mode] = extended(command, args.reference.parent)
            else:
                result[mode] = compare(command, reference)
            result[mode]["binary_sha256"] = digest(program.read_bytes())
    print(json.dumps(result, allow_nan=False))
    return int(any(item["failures"] for item in result.values()))


if __name__ == "__main__":
    raise SystemExit(main())
