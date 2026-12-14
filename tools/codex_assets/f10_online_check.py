"""Transport and calibration checks. Only synthetic WAV files in a temporary directory."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

import numpy as np

from f10_online_wav import calibration, process


def synthetic(program):
    cli = Path(__file__).resolve().with_name("f10_online_wav.py")
    with TemporaryDirectory() as work:
        root = Path(work)
        rng = np.random.default_rng(457)
        def save(name, data):
            path = root / name
            with wave.open(str(path), "wb") as w:
                w.setparams((data.shape[1], 2, 16000, 0, "NONE", "not compressed"))
                w.writeframes(data.astype("<i2").tobytes())
            return str(path)
        def call(args, code):
            p = subprocess.run([sys.executable, "-B", str(cli), "--program", str(program), *args],
                               cwd=root, capture_output=True, timeout=120)
            if p.returncode != code:
                raise ValueError(p.stderr.decode()[:300])
            return json.loads(p.stdout) if not code else None
        quiet = rng.integers(-25, 26, (16000, 2))
        moving = rng.integers(-350, 351, (16000, 2))
        ref = ["--quiet", save("quiet.wav", quiet), "--motion", save("moving.wav", moving)]
        for n in (1, 159, 160, 161, 16003):
            data = rng.integers(-4000, 4001, (n, 2))
            src = save(f"in{n}.wav", data)
            args = ["--input", src, "--output", f"out{n}.wav"]
            call(args+["--bypass"], 0)
            with wave.open(str(root / args[-1])) as w:
                values = np.frombuffer(w.readframes(n), "<i2")
                if w.getparams()[:4] != (1, 2, 16000, n) or not np.array_equal(values, data[:, 0]):
                    raise ValueError("bypass")
        before = (root / args[-1]).read_bytes()
        call(args+ref, 2)
        if (root / args[-1]).read_bytes() != before:
            raise ValueError("overwrite")
        args[-1] = "processed.wav"
        call(args+ref+["--dry-run"], 0)
        if (root / args[-1]).exists():
            raise ValueError("dry-run write")
        call(args, 2)
        call(args+["--quiet", src, "--motion", ref[3]], 2)
        call(["--input", save("mono.wav", data[:, :1]), "--output", args[-1], "--bypass"], 2)
        try:
            calibration(quiet, moving, np.zeros(99, bool))
        except ValueError:
            pass
        else:
            raise ValueError("empty selection")
        result = call(args+ref, 0)
        header = calibration(quiet, moving, np.ones(99, bool))
        expected = np.clip(np.rint(process(program, data, header, True)), -32768, 32767).astype("<i2")
        with wave.open(str(root / args[-1])) as w:
            if w.getparams()[:4] != (1, 2, 16000, n) or w.readframes(n) != expected.tobytes():
                raise ValueError("PCM mismatch")
        return dict(bypass_lengths=[1, 159, 160, 161, 16003], processed=result)


def original(program):
    # Workspace only. No local recordings are copied into the portable kit.
    from f10_digit_original import drop, fixtures, score, evidence
    from motor import activity, cases
    records = {c["case"]: (folder, raw) for c, folder, raw, _ in cases((1, 5, 9, 13))}
    early = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    training = evidence("82.results", "79480dda3ffc2e2b2f22970ebc919f61323b66907a7ce9a9becc5c32642872fb")["development"]
    rows = []
    for k, second, noise, flags, quiet, original_voice, _ in fixtures():
        if second != 5:
            continue
        folder, raw = records[k]
        cal = next(x for x in training["drops"] if x["case"] == k)
        stationary = records[k-4][1][64000:80000]
        previous = calibration(stationary, raw[48000:64000], activity(folder, 3)[1:-1])
        old = next(x for x in early["calibration"] if x["case"] == k)
        if previous != quiet.astype("=f4").tobytes()+np.array([old["background"], old["high"]], "=f8").tobytes():
            raise ValueError("early calibration drift")
        header = calibration(stationary, raw[64000:80000], activity(folder, 4)[1:-1])
        expected = quiet.astype("=f4").tobytes()+np.array([cal["mid"], cal["high"]], "=f8").tobytes()
        if header != expected or not flags.all():
            raise ValueError("calibration drift")
        for scale in (0., 1., .5):
            v = original_voice*scale
            pair = noise+v[:, None]
            process(program, pair, bytes(660), False)
            y = process(program, pair, header, True).astype(float)
            values = [score(y, v)-score(pair[:, 0], v)] if scale else list(drop(noise, y))
            rows.append(dict(k=k, scale=scale, values=values))
    return dict(rows=rows, met=len(rows) == 6 and all(
        min(row["values"]) >= (-.3 if row["scale"] else 3.) for row in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("program", type=Path)
    cli.add_argument("--original", action="store_true", help="requires full research workspace and licensed inputs")
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    exe = args.program.resolve(strict=True)
    result = dict(executed=False) if args.dry_run else synthetic(exe)
    if args.original and not args.dry_run:
        result["original"] = original(exe)
    print(json.dumps(result, allow_nan=False))
