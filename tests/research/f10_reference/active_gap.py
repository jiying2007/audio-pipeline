"""EV3: select the first qualified render window without looking at the microphone."""
import argparse
import hashlib
import json
from pathlib import Path
import wave

import numpy as np

from gap_external import (ROOT, LENGTHS, audio, checked, deviation, inspect_wav,
                          load_lock, sha256_file)


def powers(x):
    return [float(np.mean(x[150:200]**2))] + [
        float(np.mean(x[200:200+n]**2)) for n in LENGTHS]


def first(x):
    for i in range(len(x)-399):
        if min(powers(x[i:i+400])) >= 1e-5:
            return i
    return None


def evaluate(build, folder):
    lock = ROOT / "validation/hosted_aec.datasets.lock.json"
    if sha256_file(lock) != "5e8727eb88fffa4a1dc774cb64fb070fc09a8249c8382a5fe4f30cb04e6aeffc":
        raise ValueError("lock drift")
    rows, windows = [], {}
    for c in load_lock(lock)["cases"]:
        if c["scenario"] not in ("aec-doubletalk", "aec-doubletalk-movement"):
            continue
        paths = {k: folder/"cases"/c["id"]/(k+".wav") for k in ("mic", "render")}
        sizes = [inspect_wav(p, c[k]) for k, p in paths.items()]
        if any(rate != 48000 for rate, _ in sizes):
            raise ValueError("rate mismatch")
        count = min(n for _, n in sizes)//480
        with wave.open(str(paths["render"]), "rb") as f:
            x = np.frombuffer(f.readframes(count*480), "<i2").reshape(count, 480)/65536.
        i = first(x)
        info = windows[c["id"]] = dict(start_frame=i, qualified=False)
        if i is None:
            continue
        ref = audio(paths["render"], i*480, .5)
        info.update(raw=powers(x[i:i+400]), converted=powers(ref/32768.))
        if min(info["converted"]) < 1e-5:
            continue
        info["qualified"] = True
        mic = audio(paths["mic"], i*480, .5)
        data = np.column_stack((mic, ref)).tobytes()
        target, _ = checked(build, data, "intact", 1, "energy")
        for n in LENGTHS:
            zero, _ = checked(build, data, "zero", n, "energy")
            y, pause = checked(build, data, "pause", n, "energy")
            row = dict(case=c["id"], frames=n, sha256=hashlib.sha256(data).hexdigest())
            for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                region = slice(200+n+a, 200+n+b)
                row[name] = dict(candidate=deviation(target, zero, y, region),
                                 pause=deviation(target, zero, pause, region))
            rows.append(row)
    groups = []
    for n in LENGTHS:
        d = [r["total"]["candidate"]["delta_db"] for r in rows if r["frames"] == n]
        groups.append(dict(frames=n, met=bool(len(d)==2 and None not in d and
                                              max(d)<=.3 and min(d)<=-1)))
    return dict(windows=windows, rows=rows, groups=groups, met=all(g["met"] for g in groups),
                executable_sha256=sha256_file(build/"f10_energy"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("build", type=Path)
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    print(json.dumps(evaluate(args.build.resolve(), args.folder), allow_nan=False))
