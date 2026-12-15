"""FE-F10-497 fixed FSDD index 3 evaluation. No waveform export."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tempfile
import wave
from zipfile import ZipFile

import numpy as np

from .f10_common_replay import FS, db, digest, pcm, power
from .f10_sparse_replay import spectral
from .f10_stationary import extra, limit
from .f10_causal_fit import output_pcm

ARCHIVE = "beaca4fb849cad13103b2cffba913b3d7fdb5f15222da4ddd07187b3c38a757a"
PATHS = "b4346d004fb1636b80d47633b970ca13ee336638814125629aa55844ef5acb0c"
PATHS4 = "2ec1bb9b40f54a372ee65edb2b92c346769edfb32849ef75340059e5e037abe5"
VENDOR = "8e41bb98960aa4185e6bb79bae96f2612fee890694510ea44f7cd07cc90b7bc0"
EMU = "c1abf0483df2df2f2110d725fc305c7a6478604c5df77b482f602ba97565cc27"


def verify(path, expected):
    if digest(path.read_bytes()) != expected:
        raise ValueError("identity mismatch: "+path.name)


def clips(archive, pending=False):
    verify(archive, ARCHIVE)
    with ZipFile(archive) as z:
        index = 4 if pending else 3
        paths = sorted(n for n in z.namelist()
                       if re.search(rf"/recordings/[0-9]_[a-z]+_{index}\.wav$", n))
        if len(paths) != 60 or digest("\n".join(paths).encode()) != (PATHS4 if pending else PATHS):
            raise ValueError("cohort mismatch")
        for name in paths:
            blob = z.read(name)
            with wave.open(BytesIO(blob)) as stream:
                if stream.getparams()[:3] != (1, 2, 8000):
                    raise ValueError("format")
                data = np.frombuffer(stream.readframes(stream.getnframes()), "<i2").astype(float)
                if len(data) != stream.getnframes() or not np.any(data):
                    raise ValueError("empty or truncated")
            x = np.interp(np.arange(2*len(data))*0.5, np.arange(len(data)), data)
            yield digest(blob), x/np.max(abs(x))


def score(y, target, start, stop):
    aligned = y[256:].astype(float)
    sample = aligned[start:stop]
    clean = target[start:stop]
    head = min(len(clean), 80*FS//1000)
    gain = np.mean(sample*clean)/power(clean)
    onset = np.mean(sample[:head]*clean[:head])/power(clean[:head])
    return dict(sisdr=db(power(gain*clean))-db(power(sample-gain*clean)),
                gain=gain, onset=onset, noise=db(power(aligned[FS:2*FS])),
                clips=int(np.sum((y == 32767) | (y == -32768))),
                sha256=digest(y.tobytes()))


def failures(base, candidate):
    reasons = []
    if candidate["noise"] > base["noise"]-3:
        reasons.append("noise")
    if candidate["sisdr"] < base["sisdr"]-0.3:
        reasons.append("sisdr")
    for key in ("gain", "onset"):
        if (min(candidate[key], base[key]) <= 0 or
                db(candidate[key]**2) < db(base[key]**2)-1):
            reasons.append(key)
    if candidate["clips"] > base["clips"]:
        reasons.append("clips")
    return reasons


def run(args, bg, seed, peak, identity, speech):
    pos = 3*FS
    count = ((pos+len(speech)+255)//256+1+int(args.pending))*256
    target = np.zeros(count)
    target[pos:pos+len(speech)] = peak*speech
    active = np.flatnonzero(abs(target) >= 0.1*peak)
    mic = pcm(bg[:count]+target[:, None])
    ref = np.zeros(count, "<i2")
    # With zero render the sparse predictor has no taps.
    base = output_pcm(spectral(mic.astype(float)))
    if args.pending:
        from .f10_joined import delayed
        candidate = delayed(base, ref)[256:]
        label = "500"
    else:
        candidate = limit(base, ref, True)
        label = "496"
    with tempfile.TemporaryDirectory(dir=args.result.parent) as work:
        src, dst = Path(work)/"src", Path(work)/"dst"
        np.column_stack((mic, ref)).reshape(-1, 256, 3).transpose(0, 2, 1).tofile(src)
        subprocess.run([args.qemu, args.vendor, "A", src, dst], check=True,
                       capture_output=True, timeout=90)
        if dst.stat().st_size != count*2:
            raise ValueError("length")
        external = np.fromfile(dst, "<i2")
    scores = {key: score(y, target, active[0], active[-1]+1)
              for key, y in (("A", external), ("488", base), (label, candidate))}
    return dict(seed=seed, peak=peak, clip=identity, input=digest(mic.tobytes()),
                scores=scores, failures=failures(scores["488"], scores[label]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("archive", "vendor", "qemu", "result"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--pending", action="store_true", help="FE-501, index 4 only")
    args = parser.parse_args()
    verify(args.vendor, VENDOR)
    verify(args.qemu, EMU)
    verify(Path(__file__).with_name("f10_stationary.py"),
           "8537ac48437424439f74d0a653bfe81e515be6aeb8bc84a17296c6bcb44f0f66")
    if args.pending:
        verify(Path(__file__).with_name("f10_joined.py"),
               "8284e8231454617b854d6415882c2a1ab75e4072cf528f499f9052fa2e253e07")
        verify(Path(__file__).with_name("f10_causal_fit.py"),
               "f21c44bcd93ca1068dfb33e7bf972d7e881b80b5dfbcd04f6d3e6c0ffb4a02a3")
    inputs = list(clips(args.archive, args.pending))
    rows = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for seed in (493, 494):
            bg = next(extra(seed))[1]
            for peak in (4000, 800):
                futures = [pool.submit(run, args, bg, seed, peak, key, x) for key, x in inputs]
                rows.extend(f.result() for f in futures)
                print(len(rows), "measured", flush=True)
    if len({r["input"] for r in rows}) != 240:
        raise ValueError("duplicate")
    result = dict(archive=ARCHIVE, paths=PATHS4 if args.pending else PATHS, vendor=VENDOR, qemu=EMU,
                  rows=rows, passed=sum(not r["failures"] for r in rows))
    args.result.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
