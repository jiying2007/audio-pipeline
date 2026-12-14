"""FE-F10-285: verify FSDD inputs in memory. Never render or export audio."""
import argparse
from hashlib import sha1, sha256
from io import BytesIO
import json
from pathlib import Path
import wave
from zipfile import ZipFile

import numpy as np


def inspect_archive(path):
    manifest = (Path(__file__).resolve().parents[2] / "docs/research/frontend-evolution-v1"
                / "FE_F10_285_INPUTS.json").read_bytes()
    if sha256(manifest).hexdigest() != "b4e02c90331a57cb3bab5eaf99518fe31fd4ba6a04c4481c28d12125c5e3712b":
        raise ValueError("manifest drift")
    meta = json.loads(manifest)
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != meta["archive_sha256"]:
        raise ValueError("archive drift")
    blobs = {r["path"]: r for r in meta["files"]}
    speakers = sorted({p.split("_")[1] for p in blobs})
    if len(speakers) != 6 or len(blobs) != 60:
        raise ValueError("coverage")
    records, clips = [], []
    with ZipFile(BytesIO(raw)) as z:
        if z.comment.decode() != meta["commit"]:
            raise ValueError("archive revision")
        prefix = "free-spoken-digit-dataset-"+meta["commit"]+"/"
        for speaker in speakers:
            parts = []
            for digit in range(10):
                name = f"recordings/{digit}_{speaker}_0.wav"
                blob = z.read(prefix+name)
                git = sha1(f"blob {len(blob)}\0".encode()+blob).hexdigest()
                if git != blobs[name]["sha"] or len(blob) != blobs[name]["size"]:
                    raise ValueError("blob drift")
                with wave.open(BytesIO(blob), "rb") as wav:
                    if wav.getparams()[:3] != (1, 2, 8000) or wav.getcomptype() != "NONE":
                        raise ValueError("format")
                    count = wav.getnframes()
                    pcm = wav.readframes(count)
                    if not count or len(pcm) != 2*count:
                        raise ValueError("length")
                records.append(dict(path=name, samples=count, sha256=sha256(blob).hexdigest()))
                parts.append(np.frombuffer(pcm, dtype="<i2"))
            samples = np.concatenate(parts)[:16000].astype(float)
            if samples.size != 16000 or not np.any(samples):
                raise ValueError("insufficient signal")
            x = np.interp(np.arange(32000)*.5, np.arange(16000), samples)
            clips.append(x/np.max(np.abs(x)))
    hashes = [sha256(x.astype("<f8").tobytes()).hexdigest() for x in clips]
    if len(set(hashes)) != 6 or len({f["sha256"] for f in records}) != 60:
        raise ValueError("duplicates")
    return dict(files=records, clip_sha256=hashes, commit=meta["commit"]), clips


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    info, _ = inspect_archive(args.archive)
    print(json.dumps(dict(files=len(info["files"]), clips=len(info["clip_sha256"]))
                     if args.dry_run else info, allow_nan=False))
