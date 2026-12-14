"""FE-F10-45. Evaluation only, full paired WAVs stay outside the repository."""
import argparse
import hashlib
import json
from pathlib import Path
import wave
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np

from meeting_transfer import ZIP, checked, first_window, labels, local_ids
from phase_transfer import candidate, capture, process
from power_analysis import ROOT, limit


def verify(data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("source digest mismatch")


def windows(ami, arrays, lock):
    with ZipFile(checked(ami/ZIP)) as archive:
        root = ET.fromstring(archive.read("corpusResources/meetings.xml"))
        seen = set()
        for name in ("ES2004a", "IS1009a", "TS3003a"):
            local_ids(root, name, seen)
        for name in ("ES2014a", "TS3007a"):
            agents = local_ids(root, name, seen)
            channels = []
            for index in (1, 2):
                file = arrays/f"{name}.Array1-0{index}.wav"
                verify(file.read_bytes(), lock[file.name])
                with wave.open(str(file), "rb") as audio:
                    if audio.getparams()[:3] != (1, 2, 16000):
                        raise ValueError("geometry drift")
                    samples = np.frombuffer(audio.readframes(audio.getnframes()), "<i2")
                    if len(samples) != audio.getnframes():
                        raise ValueError("truncated stream")
                    channels.append(samples)
            if len(channels[0]) != len(channels[1]) or np.array_equal(*channels):
                raise ValueError("unusable pair")
            length = len(channels[0])//160
            masks = [labels([archive.read(f"words/{name}.{agent}.words.xml")], length)[0]
                     for agent in agents]
            total = np.sum(masks, axis=0)
            for mask in masks:
                start = first_window(mask, total > mask)
                if start is None:
                    yield dict(meeting=name, unavailable="no window"), None
                    continue
                pair = np.column_stack([x[160*start:160*(start+200)] for x in channels])
                if pair.shape != (32000, 2) or np.array_equal(pair[:, 0], pair[:, 1]):
                    raise ValueError("invalid paired segment")
                x = pair.astype(float)
                gain = np.max(abs(x))
                powers = np.sum(x*x, axis=0)
                if min(powers) <= 0:
                    raise ValueError("silent channel")
                info = dict(meeting=name, start_frame=start, samples=len(channels[0]),
                            coverage=int(mask[start:start+200].sum()),
                            sha256=hashlib.sha256(pair.tobytes()).hexdigest(),
                            level_db=10*np.log10(powers[1]/powers[0]),
                            correlation=np.sum(x[:, 0]*x[:, 1])/np.sqrt(np.prod(powers)))
                yield info, x/gain


def evaluate(build, single, programs, profile, near):
    first, second = [capture(build, profile, np.pad(v, (32000, 0))) for v in near.T]
    base = first[:, 323:]
    data = first[:, :323]
    original, count = candidate(build, data.tobytes())
    copied, copy_count = process(single, np.column_stack((data, first[:, 3:163])))
    if copied.tobytes() != original.tobytes() or count != copy_count:
        raise ValueError("duplicate-channel control failed")
    spatial, actual = process(single, np.column_stack((data, second[:, 3:163])))
    target = near[:-160, 0]/32768
    energy = np.sum(target*target)
    if not energy:
        raise ValueError("empty target")

    def score(y):
        out = y[201:, :160].astype(float).ravel()
        return np.array([np.sum(out*target), np.sum((out-target)**2)])/energy

    normal = score(base)
    results = {}
    for name, y in (("peak", original), ("single", spatial)):
        results[name] = (score(y)-normal).tolist()
    for name, program in zip(("phase", "delay"), programs):
        y, _ = limit(program, base, original[:, :160])
        results[name] = (score(y)-normal).tolist()
    return dict(dt_frames=int(first[200:, 2].sum()), original_count=count, spatial_count=actual,
                changed=original[:, :160].tobytes() != spatial[:, :160].tobytes(),
                normal=normal.tolist(), deltas=results)


def run(ami, arrays, paths):
    lock = json.loads((ROOT/"FE_F10_45_INPUTS.json").read_text())
    for name, path in zip(("phase", "delay"), paths[4:]):
        verify(path.read_bytes(), lock["programs"][name])
    for i, path in enumerate(paths[:4]):
        backend = ("MDF", "NLMS")[i % 2]
        flags = (path/"CMakeCache.txt").read_text().splitlines()
        if "AP_AEC_BACKEND:STRING="+backend not in flags or "AP_NS_ESTIMATOR:STRING=EMA" not in flags:
            raise ValueError("unexpected build")
        for exe in (("reference/f10_fixed", "f10_peak") if i < 2 else ("f10_single",)):
            verify((path/exe).read_bytes(), lock["programs"][backend+"/"+exe])
    try:
        verify(b"", next(iter(lock["audio"].values())))
    except ValueError:
        pass
    else:
        raise ValueError("negative control failed")
    clips, rows = [], []
    for info, pair in windows(ami, arrays, lock["audio"]):
        clips.append(info)
        if pair is None:
            continue
        for peak in (750, 3000):
            for i, backend in enumerate(("MDF", "NLMS")):
                for profile in ("call", "assistant"):
                    score = evaluate(paths[i], paths[i+2]/"f10_single", paths[4:], profile,
                                     np.rint(peak*pair))
                    rows.append(dict(meeting=info["meeting"], clip=info["sha256"], peak=peak,
                                     backend=backend, profile=profile, **score))
    if len(clips) != 8 or not rows:
        raise ValueError("missing coverage")
    return dict(clips=clips, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ami", type=Path)
    parser.add_argument("arrays", type=Path)
    parser.add_argument("paths", type=Path, nargs=6, help="MDF33 NLMS33 MDF35 NLMS35 phase delay")
    args = parser.parse_args()
    print(json.dumps(run(args.ami, args.arrays, args.paths), allow_nan=False))
