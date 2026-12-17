"""FE-F10-489 fixed local development recording comparison."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np

from .f10_common_replay import FS, digest, db, power
from .f10_sparse_replay import render

LOCK = "716325b1d522df57943402c81860c5beb78ff869e4ce19f34c20be79f4c5bba8"


def read(path, count):
    with wave.open(str(path), "rb") as stream:
        if (stream.getframerate(), stream.getnchannels(), stream.getsampwidth()) != (FS, 2, 2):
            raise ValueError("format")
        return np.frombuffer(stream.readframes(count), "<i2").reshape(count, 2)


def score(signal, ref):
    x = signal.astype(float)/32768
    y = ref.astype(float)/32768
    y -= y.mean()
    size = 1 << (2*len(y)-1).bit_length()
    cross = np.fft.irfft(np.fft.rfft(x-x.mean(), size)*np.fft.rfft(y, size).conj())
    peak = np.max(np.abs(np.r_[cross[:1025], cross[-1024:]]))
    energy = np.sum(y*y)
    return dict(level=db(power(x)), correlated=db(peak**2/(energy*len(y))) if energy > 1e-7 else None,
                clips=int(np.sum((signal == 32767) | (signal == -32768))),
                sha256=digest(signal.tobytes()))


def compare(rows):
    output = []
    for start in range(0, 16, 4):
        bg, near, far = rows[start:start+3]
        def delta(row, key):
            return row["spectral"][key]-row["A"][key]
        level = delta(near, "level")
        noise = delta(bg, "level")-level
        echo = delta(far, "correlated")-level
        output.append(dict(first=start+1, near=level, noise=noise, echo=echo,
                           passed=bool(level >= -1.5 and noise <= -2 and echo <= 0) and
                           all(not row["spectral"]["clips"] for row in rows[start:start+4])))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "audio", "vendor", "qemu", "result"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    blob = args.manifest.read_bytes()
    if digest(blob) != LOCK:
        raise ValueError("manifest")
    rows = []
    with tempfile.TemporaryDirectory(dir=args.result.parent) as folder:
        src, dst = Path(folder)/"src", Path(folder)/"dst"
        for case in json.loads(blob)["cases"]:
            root = args.audio/case["id"]
            for filename, wanted in case["original_sha256"].items():
                if digest((root/filename).read_bytes()) != wanted:
                    raise ValueError("source mismatch")
            start, stop = (FS*t for t in case["window_sec"])
            count = ((stop+255)//256+1)*256
            mic = read(root/"mic.wav", count)
            ref = read(root/"ref_raw.wav", count)[:, 0]
            np.column_stack((mic, ref)).reshape(-1, 256, 3).transpose(0, 2, 1).tofile(src)
            dst.unlink(missing_ok=True)
            subprocess.run([args.qemu, args.vendor, "A", src, dst], check=True,
                           capture_output=True, timeout=90)
            if dst.stat().st_size != count*2:
                raise ValueError("length")
            row = dict(case=case["case"], scene=case["scene"], input=digest(src.read_bytes()))
            for name, y in (("A", np.fromfile(dst, "<i2")), ("spectral", render(mic, ref, 3))):
                row[name] = score(y[start+256:stop+256], ref[start:stop])
            rows.append(row)
            print(case["case"], "measured", flush=True)
    result = dict(rows=rows, comparisons=compare(rows), manifest=LOCK)
    args.result.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
