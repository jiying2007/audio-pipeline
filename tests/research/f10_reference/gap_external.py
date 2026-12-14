"""FE-F10-15-EV. Fixed validation-only AEC Challenge transfer check."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import wave

import numpy as np

from history import checked, deviation, LENGTHS

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "validation/tools"))
from build_hosted_aec_corpus import inspect_wav, load_lock, sha256_file


def audio(path, start, gain):
    with wave.open(str(path), "rb") as f:
        f.setpos(start)
        data = np.frombuffer(f.readframes(192000), "<i2")
    if data.size != 192000:
        raise ValueError("short stream")
    h = np.hanning(97) * np.sinc(0.3 * np.arange(-48, 49))
    samples = np.rint(gain * np.convolve(data, h/h.sum(), mode="same")[::3])
    if samples.min() < -32768 or samples.max() > 32767:
        raise ValueError("resampling overflow")
    return samples.astype(np.int16).reshape(400, 160)


def evaluate(build, folder, gain):
    lock = ROOT / "validation/hosted_aec.datasets.lock.json"
    if sha256_file(lock) != "5e8727eb88fffa4a1dc774cb64fb070fc09a8249c8382a5fe4f30cb04e6aeffc":
        raise ValueError("lock drift")
    rows = []
    for case in load_lock(lock)["cases"]:
        paths = {k: folder / "cases" / case["id"] / (k+".wav") for k in ("mic", "render")}
        sizes = [inspect_wav(p, case[k]) for k, p in paths.items()]
        start = (min(n for _, n in sizes) - 192000) // 2
        if start < 0 or any(rate != 48000 for rate, _ in sizes):
            raise ValueError("invalid geometry")
        mic, ref = (audio(paths[k], start, gain) for k in ("mic", "render"))
        data = np.column_stack((mic, ref)).tobytes()
        target, _ = checked(build, data, "intact", 1, "energy")
        for length in LENGTHS:
            zero, _ = checked(build, data, "zero", length, "energy")
            candidate, pause = checked(build, data, "pause", length, "energy")
            end = 200 + length
            row = dict(case=case["id"], scenario=case["scenario"], frames=length, start=start,
                       reference_power=np.mean((ref[200:end]/32768.)**2),
                       input_sha256=hashlib.sha256(data).hexdigest())
            for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                region = slice(end+a, end+b)
                row[name] = dict(candidate=deviation(target, zero, candidate, region),
                                 pause=deviation(target, zero, pause, region))
            rows.append(row)
    groups = []
    for n in LENGTHS:
        values = [r["total"]["candidate"]["delta_db"] for r in rows
                  if r["frames"] == n and r["scenario"] in
                  ("aec-farend-singletalk", "aec-farend-singletalk-movement")]
        if len(values) != 4:
            raise ValueError("expected two static and two moving far-end views")
        met = None not in values and max(values) <= .3 and min(values) <= -1.
        groups.append(dict(frames=n, met=bool(met)))
    return dict(rows=rows, groups=groups, gain=gain, met=all(g["met"] for g in groups),
                executable_sha256=sha256_file(build / "f10_energy"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--headroom", action="store_true")
    args = parser.parse_args()
    result = evaluate(args.build.resolve(), args.corpus, .5 if args.headroom else 1.)
    print(json.dumps(result, allow_nan=False))
