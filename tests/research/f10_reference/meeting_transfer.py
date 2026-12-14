"""FE-F10-19. Evaluation-only AMI prefixes excluded. No transcript or audio output."""
import argparse
import hashlib
import json
from pathlib import Path
import wave
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np

from meeting import FRAMES, HASHES, ZIP, checked, labels
from period_transfer import REFERENCE, render, sources
from verify_period import peak_bins


def local_ids(root, meeting, seen):
    matches = [m for m in root if m.get("observation") == meeting]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous meeting")
    speakers = matches[0]
    if sorted(s.get("nxt_agent", "") for s in speakers) != list("ABCD"):
        raise ValueError("roster mismatch")
    ids = {s.get("global_name", "").strip() for s in speakers}
    if len(ids) != 4 or "" in ids or ids & seen:
        raise ValueError("invalid or repeated speaker")
    seen.update(ids)
    return "ABCD"


def first_window(target, others):
    if target.ndim != 1 or target.shape != others.shape:
        raise ValueError("unaligned annotations")
    if len(target) < FRAMES+200:
        return None

    def counts(mask):
        c = np.concatenate(([0], np.cumsum(mask[FRAMES:], dtype=np.int64)))
        return c[200:]-c[:-200]

    valid = np.flatnonzero((counts(target) >= 150) & (counts(others) == 0))
    return FRAMES+int(valid[0]) if len(valid) else None


def clips(folder):
    seen = set()
    with ZipFile(checked(folder/ZIP)) as z:
        root = ET.fromstring(z.read("corpusResources/meetings.xml"))
        for name in HASHES:
            if name == ZIP:
                continue
            meeting = name.split(".")[0]
            agents = local_ids(root, meeting, seen)
            with wave.open(str(checked(folder/name)), "rb") as f:
                if f.getparams()[:3] != (1, 2, 16000):
                    raise ValueError("geometry changed")
                length = f.getnframes()//160
                masks = [labels([z.read(f"words/{meeting}.{s}.words.xml")], length)[0]
                         for s in agents]
                total = np.sum(masks, axis=0)
                for s, mask in zip(agents, masks):
                    start = first_window(mask, total > mask)
                    info = dict(meeting=meeting, agent=s, start_frame=start)
                    if start is None:
                        yield dict(info, missing="no window"), None
                        continue
                    f.setpos(start*160)
                    pcm = f.readframes(32000)
                    if len(pcm) != 64000:
                        raise ValueError("short clip")
                    x = np.frombuffer(pcm, "<i2").astype(float)
                    peak = np.max(abs(x))
                    if not peak:
                        yield dict(info, missing="silent"), None
                        continue
                    info.update(coverage=int(mask[start:start+200].sum()),
                                sha256=hashlib.sha256(pcm).hexdigest())
                    yield info, x/peak


def reasons(peaks, first, actual):
    if any(v.shape != (400,) for v in (peaks, first, actual)) or first[:200].any():
        raise ValueError("unexpected timeline")
    current, old = peaks[200:], peaks[180:380]
    active = first[200:].astype(bool)
    now = active & np.isfinite(current)
    pair = now & np.isfinite(old)
    passed = pair & (abs(current-old) >= 1)
    if actual[:200].any() or not np.array_equal(actual[200:], passed):
        raise ValueError("frequency gate reconstruction failed")
    return dict(no_current=int((active & ~now).sum()), no_previous=int((now & ~pair).sum()),
                stable=int((pair & ~passed).sum()), passed=int(passed.sum()))


def evaluate(dirs, name, signal):
    for peak in (3000, 750):
        near = np.rint(signal*peak)
        x = near[:-160]/32768
        energy = np.dot(x, x)
        if not energy:
            raise ValueError("zero target energy")
        for backend, folder in dirs.items():
            for profile in ("call", "assistant"):
                state = {}

                def observe(mode, samples, flags):
                    state[mode] = flags
                    if mode == "moving":
                        state["bins"] = peak_bins(samples)

                row = dict(source=name, peak=peak, backend=backend, profile=profile)
                for mode, result, count in render(folder, profile, near, observe):
                    y = result[201:, :160].astype(float).ravel()
                    row[mode] = dict(projection=np.dot(x, y)/energy,
                                     relative_error=np.sum((x-y)**2)/energy)
                    if mode == "normal":
                        row["dt_frames"] = count
                    if mode in ("filtered", "moving"):
                        row[mode]["extra"] = count
                row["reasons"] = reasons(state["bins"], state["filtered"], state["moving"])
                yield row


def experiment(ami, p808, dirs):
    for name, folder in dirs.items():
        config = (folder/"CMakeCache.txt").read_text().splitlines()
        if "AP_AEC_BACKEND:STRING="+name not in config or "AP_NS_ESTIMATOR:STRING=EMA" not in config:
            raise ValueError("backend mismatch")
    old = json.loads(REFERENCE.with_name("FE_F10_18.results.json").read_text())
    if hashlib.sha256(Path(__file__).with_name("replay.c").read_bytes()).hexdigest() != old[
            "sha256"]["tests/research/f10_reference/replay.c"]:
        raise ValueError("candidate source drift")
    controls = [r for name, x in sources(p808) for r in evaluate(dirs, name, x)]
    if [{k:v for k,v in r.items() if k != "reasons"} for r in controls] != old["validation"]["speech"]:
        raise ValueError("P.808 drift")
    selected, rows = [], []
    for info, x in clips(ami):
        selected.append(info)
        if x is not None:
            rows.extend(evaluate(dirs, info["meeting"]+"."+info["agent"], x))
    if len(selected) != 12 or len(rows) != 8*sum("missing" not in s for s in selected):
        raise ValueError("coverage mismatch")
    return dict(clips=selected, ami=rows, p808=controls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("ami", "p808", "mdf", "nlms"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(experiment(args.ami, args.p808, {"MDF":args.mdf, "NLMS":args.nlms}),
                     allow_nan=False))
