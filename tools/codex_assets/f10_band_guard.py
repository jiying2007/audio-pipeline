"""FE-F10-503. Training split only, four development speakers."""
import argparse
from collections import deque
from io import BytesIO
import hashlib
import json
from pathlib import Path
import wave
from zipfile import ZipFile

import numpy as np

from .f10_common_replay import FS, digest, pcm
from .f10_causal_fit import output_pcm
from .f10_joined import delayed, evaluate
from .f10_onset_eval import verify, score, failures
from .f10_sparse_replay import spectral
from .f10_stationary import extra, limit


def development(path, folder):
    manifest = folder/"FE_F10_434_INPUTS.json"
    verify(manifest, "a2b391ef26c0760271b82bbcce836c4ca47da4b87c612aab145306e0820bb7d3")
    meta = json.loads(manifest.read_bytes())
    verify(path, meta["archive_sha256"])
    seen = set()
    with ZipFile(path) as z:
        if z.comment.decode() != meta["commit"]:
            raise ValueError("commit")
        for record in meta["files"]:
            name = record["path"]
            if name.split("_")[1] not in meta["speakers"][:4]:
                continue
            if not name.endswith("_5.wav"):
                raise ValueError("role")
            raw = z.read("free-spoken-digit-dataset-"+meta["commit"]+"/"+name)
            sha = hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
            if sha != record["sha"] or len(raw) != record["size"] or sha in seen:
                raise ValueError("identity")
            seen.add(sha)
            with wave.open(BytesIO(raw)) as stream:
                if stream.getparams()[:3] != (1, 2, 8000):
                    raise ValueError("format")
                n = stream.getnframes()
                data = np.frombuffer(stream.readframes(n), "<i2").astype(float)
                if n != len(data) or not np.any(data):
                    raise ValueError("PCM")
            x = np.interp(np.arange(n*2)*0.5, np.arange(n), data)
            yield digest(raw), x/np.max(abs(x))
    if len(seen) != 40:
        raise ValueError("coverage")


def band_guard(y, ref, hops=1, short=False, confirm=False):
    if len(y) != len(ref) or len(y) % 256:
        raise ValueError("unaligned")
    out = y.copy()
    history = deque(maxlen=32)
    taper = np.hanning(512)
    narrow_history = deque(maxlen=32)
    narrow_taper = np.hanning(256)
    previous = False
    start = 0
    for i in range(256, len(y), 256):
        power = abs(np.fft.rfft(y[i-256:i+256]*taper))**2
        if short:
            narrow = abs(np.fft.rfft(y[i:i+256]*narrow_taper))**2
        if len(history) == 32:
            base = np.mean(history, axis=0)
            if short:
                current = np.convolve(narrow[5:58], np.ones(3), "valid")
                band_base = np.mean(narrow_history, axis=0)
                normal = np.convolve(band_base[5:58], np.ones(3), "valid")
            else:
                band_base = base
                current = np.convolve(power[10:116], np.ones(6), "valid")
                normal = np.convolve(base[10:116], np.ones(6), "valid")
            active = current > np.maximum(5*normal, 0.001*band_base.sum())
            detected = np.any(active & previous) if confirm else np.any(active)
            previous = active
            if np.any(power > np.maximum(12*base, 0.01*base.sum())) or detected:
                out[start:i] = limit(y[start:i], ref[start:i], True)
                out[i-256*hops:i] = y[i-256*hops:i]
                start = i+256
        history.append(power)
        if short:
            narrow_history.append(narrow)
    out[start:] = limit(y[start:], ref[start:], True)
    return np.pad(out, (256*hops, 0))[:len(out)]


def compare(archive, folder, hops, short, confirm):
    inputs = list(development(archive, folder))
    rows = []
    for seed in (493, 494):
        bg = next(extra(seed))[1]
        for peak in (4000, 800):
            for identity, speech in inputs:
                n = ((3*FS+len(speech)+255)//256+2)*256
                target = np.zeros(n)
                target[3*FS:3*FS+len(speech)] = peak*speech
                active = np.flatnonzero(abs(target) >= 0.1*peak)
                mic = pcm(bg[:n]+target[:, None])
                ref = np.zeros(n, "<i2")
                base = output_pcm(spectral(mic.astype(float)))
                metrics = {}
                label_new = "503" if hops == 1 else "504"
                if short:
                    label_new = "506" if confirm else "505"
                tail = 256*(hops-1)
                candidate = band_guard(np.pad(base, (0, tail)), np.pad(ref, (0, tail)),
                                       hops, short, confirm)
                for label, signal in (("488", base), ("500", delayed(base, ref)[256:]),
                                      (label_new, candidate[256*hops:])):
                    metrics[label] = score(signal, target, active[0], active[-1]+1)
                old, new = (failures(metrics["488"], metrics[label]) for label in ("500", label_new))
                rows.append(dict(seed=seed, peak=peak, clip=identity, old=old, new=new,
                                 input=digest(mic.tobytes()), metrics=metrics))
    return dict(rows=rows, old=sum(not r["old"] for r in rows),
                new=sum(not r["new"] for r in rows),
                lost=sum(bool(r["new"]) and not r["old"] for r in rows),
                lost_items=sum(len(set(r["new"])-set(r["old"])) for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--training", type=Path)
    parser.add_argument("--hops", type=int, choices=(1, 2), default=1)
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if args.short and args.hops != 1:
        parser.error("short requires one hop")
    if args.confirm and not args.short:
        parser.error("confirm requires short")
    result = (compare(args.training, args.folder, args.hops, args.short, args.confirm) if args.training
              else evaluate(args.folder, lambda x, r: band_guard(x, r, args.hops, args.short, args.confirm),
                            256*args.hops))
    if args.confirm:
        result["confirm"] = True
    if args.short:
        result["short"] = True
    if args.hops == 2:
        result["pending_samples"] = 512
    args.result.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
