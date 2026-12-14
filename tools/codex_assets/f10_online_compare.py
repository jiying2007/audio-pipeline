"""Compare the integrated C stream against the frozen two-stage reference."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_digit_spatial_gain import binaries, clips, evidence, extractor, measure, setups, status, stream, waveform


def evaluate(reference, parent, probe, coherence, archive, timer, qemu, folder, dry_run):
    model = evidence("452.results", reference)["development"]["model"]
    rows = evidence("445.results", parent)["development"]["rows"]
    probe = binaries(probe, ["18f6332c75fd213aa2c0246d4edb56c0cc564831d887e12cfed25d589d1b442d","923be39e7bfd0b626cbf97715cb03d9cc590bdc7326f41589555aa593e52f097"])
    timer = binaries(timer, ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7","a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"])
    files = [folder / k for k in ("host", "san", "arm")]+[qemu]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in files] != ["a19a376a684be4025b76e3bf630de2a5c837ce1ba389db5fcd9210d08ac7da75","da7777328022838797c414dc640d5eb0721922511f9f4488c2e1264a16d4bdf3","b872a3498760e56ff55214ce2142bf96c716a94c2e149e49ec0096bbe7f60039","c1abf0483df2df2f2110d725fc305c7a6478604c5df77b482f602ba97565cc27"]:
        raise ValueError("kit identity")
    commands = [[files[0]], [files[1]], [qemu, "-cpu", "cortex-a7", files[2]]]
    audio = clips(archive)
    feature = extractor(coherence)
    for cmd in commands:
        for payload, code in [(b"", 1), (bytes(660)+bytes([2]), 2), (bytes(661), 2),
                              (bytes(660)+bytes([1])+np.full(320, np.nan, "=f4").tobytes(), 3)]:
            p = subprocess.run(cmd, input=payload, capture_output=True, timeout=30)
            if p.returncode != code or p.stdout or p.stderr:
                raise ValueError("invalid transport")
    if dry_run:
        return dict(views=len(rows), clips=len(audio))
    setup = setups([])
    start = 140*160+37

    def check(row):
        quiet, cal, bg, noise = setup[row["k"], 0][:4]
        pair = bg.copy()
        digest, v = audio[row["index"]]
        if digest != row["sha256"]:
            raise ValueError("identity")
        voice = v*row["peak"]
        end = start+len(v)
        pair[start:end] += voice[:, None]
        mask = (np.frombuffer(bytes.fromhex(row["paired"]["wire"]), np.uint8) & 1) != 0
        raw, action = stream(timer, feature.features(pair), mask, model)
        expected = waveform(probe, quiet, cal, pair, action)
        hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(331, 320)
        data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
        data += b"".join(bytes([1])+h.tobytes() for h in hops)
        def run(cmd, count):
            p = subprocess.run(cmd, input=data[:660+count*1281], capture_output=True, check=True, timeout=30)
            if p.stderr or len(p.stdout) != count*162*4:
                raise ValueError("output")
            return p.stdout
        out = run(commands[0], 331)
        if run(commands[0], 180) != out[:180*162*4] or run(commands[1], 331) != out:
            raise ValueError("host prefix or sanitizer")
        arm = run(commands[2], 331)
        def compare(buf):
            y = np.frombuffer(buf, "=f4").reshape(331, 162)
            if y[0, 161] or not np.isfinite(y).all():
                raise ValueError("initial state")
            out = y[1:]
            r = out[:, 161] > 0
            m = out[:, 160] > 0
            metrics = measure(out, pair, noise, start, voice)
            j = np.arange(330)
            speech = ((j+2)*160 > start) & (j*160 < end)
            first = (end+159)//160
            return dict(raw=int((r != raw).sum()), action=int(((r & m) != action).sum()),
                        mask=int((out[:, 160] != expected[:, 160]).sum()),
                        exact=out[:, :160].tobytes() == expected[:, :160].tobytes(),
                        max_error=float(np.max(np.abs(out[:, :160]-expected[:, :160]))),
                        metrics=metrics, stats=status(r, r & m, speech, slice(first, first+20), metrics))
        return dict(index=row["index"], k=row["k"], peak=row["peak"], host=compare(out), arm=compare(arm),
                    target_equal=out == arm)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, rows))
    if len(results) != 160:
        raise ValueError("coverage")
    def totals(key):
        group = [r[key] for r in results]
        return dict(raw=sum(x["raw"] for x in group), mask=sum(x["mask"] for x in group),
                    action=sum(x["action"] for x in group), exact=sum(x["exact"] for x in group),
                    max_error=max(x["max_error"] for x in group),
                    stats=np.sum([x["stats"] for x in group], axis=0).tolist())
    return dict(rows=results, host=totals("host"), arm=totals("arm"),
                target_equal=sum(r["target_equal"] for r in results))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("probe", "coherence", "archive", "timer", "qemu", "folder"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
