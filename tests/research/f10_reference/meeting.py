"""FE-F10-14. Aggregate AMI word-interval proxies, never export text or PCM."""
import argparse
from decimal import Decimal, InvalidOperation, ROUND_CEILING
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import wave
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "validation/tools"))
from run_validation_engine import vad_stats

FRAMES = 18000
ZIP = "ami_public_manual_1.6.2.zip"
HASHES = {
    ZIP: "b56e5babb2496b8795deeeda7e71178d7fbc9963f94276cf2a3f4b56ebbc9f9d",
    "ES2004a.Mix-Headset.wav": "3e2560b19bee6952c7c7ce041b0f1ea8a7ea9468044c4eea79d2a2c67e24ab0f",
    "IS1009a.Mix-Headset.wav": "6eb5a0ede0d9e72794f976ce7bea5b78133eae969f99b4c5418b43c2468d25b1",
    "TS3003a.Mix-Headset.wav": "b6ce59ff735c234afdd94b13744aa26f6785af746170543fd03b33160e920a6d",
}


def checked(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != HASHES.get(path.name):
        raise ValueError("AMI source mismatch")
    return path


def prefix(stream):
    with wave.open(stream, "rb") as audio:
        if audio.getparams()[:3] != (1, 2, 16000):
            raise ValueError("expected mono PCM16 at 16 kHz")
        pcm = audio.readframes(FRAMES * 160)
        if len(pcm) != FRAMES * 320:
            raise ValueError("short prefix")
        return pcm


def index(t):
    return int((100 * t - Decimal("0.5")).to_integral_value(rounding=ROUND_CEILING))


def labels(files, frames=FRAMES):
    mask = np.zeros(frames, dtype=bool)
    duration = Decimal(frames)/100
    zero = 0
    for xml in files:
        for word in ET.fromstring(xml).iter("w"):
            if word.get("punc") == "true" or not (word.text or "").strip():
                continue
            try:
                a, b = (Decimal(word.attrib[key]) for key in ("starttime", "endtime"))
            except (KeyError, InvalidOperation) as exc:
                raise ValueError("missing or malformed timestamp") from exc
            if not (a.is_finite() and b.is_finite() and 0 <= a <= b):
                raise ValueError("invalid word interval")
            if a < duration:
                zero += a == b
                mask[index(a):index(min(b, duration))] = True
    return mask, zero


def compare(y, off, on):
    if not (len(y) == len(off) == len(on) and y.any() and not y.all()):
        raise ValueError("unaligned or single-class labels")

    def stats(x):
        return vad_stats(y.tolist(), [{"vad_active": v} for v in x.tolist()])

    return {"positive": int(y.sum()), "frames": len(y), "on": stats(on), "off": stats(off),
            "added_tp": int((y & on & ~off).sum()), "lost_tp": int((y & off & ~on).sum()),
            "added_fp": int((~y & on & ~off).sum()), "lost_fp": int((~y & off & ~on).sum())}


def trace(build, profile, arm, pcm):
    raw = subprocess.check_output([build / "f10_meeting", profile, arm], input=pcm)
    rows = np.frombuffer(raw, np.float64).reshape(FRAMES, 8)
    if not np.isfinite(rows).all() or not np.isin(rows[:, 2], [0, 1]).all():
        raise ValueError("invalid probe output")
    return rows[:, 2].astype(bool)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("mdf", type=Path)
    parser.add_argument("nlms", type=Path)
    args = parser.parse_args()
    results = []
    with ZipFile(checked(args.source / ZIP)) as archive:
        for name in HASHES:
            if name == ZIP:
                continue
            meeting = name.split(".")[0]
            y, zero = labels(archive.read(f"words/{meeting}.{s}.words.xml") for s in "ABCD")
            pcm = prefix(str(checked(args.source / name)))
            for backend, build in [("MDF", args.mdf), ("NLMS", args.nlms)]:
                for profile in ("call", "assistant"):
                    off, on = (trace(build, profile, arm, pcm) for arm in ("off", "on"))
                    results.append(dict(source=name, backend=backend, profile=profile,
                                        zero_duration=zero, direct=compare(y, off, on),
                                        shifted=compare(y[:-1], off[1:], on[1:])))
    print(json.dumps({"sha256": HASHES, "results": results}, allow_nan=False))


if __name__ == "__main__":
    main()
