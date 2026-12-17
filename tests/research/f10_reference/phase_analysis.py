"""FE-F10-34. Paired delayed mixtures with an unmodified primary stream."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from adapt_hold import measure
from freeze import compare, fixed, probe, signals
from peak_analysis import candidate


def secondary(folder, profile, scene, delay):
    mic, render, _ = signals(scene)
    clean_echo = signals("echo")[0]
    # Shift the isolated source during dataset creation, never the capture path.
    shifted = np.pad(mic-clean_echo, 2)[2-delay:2-delay+len(mic)]
    pair = np.column_stack(((clean_echo+shifted).reshape(400, 160), render.reshape(400, 160)))
    if not np.isfinite(pair).all() or abs(pair).max() > 32767:
        raise ValueError("unsafe mixture")
    frames = probe(folder/"reference/f10_fixed", profile, pair.astype(np.int16).tobytes(), 483)
    return frames[:, 3:163]


def check_bad(exe):
    header = np.zeros(483, np.float32)
    header[0] = .1
    header[-1] = np.nan
    for length, code in ((482, 11), (483, 12)):
        p = subprocess.run([exe, "normal"], input=header[:length].tobytes(),
                           capture_output=True, timeout=10)
        if p.returncode != code or p.stdout or p.stderr:
            raise ValueError("secondary error handling")


def process(exe, packet):
    p = subprocess.run([exe, "normal"], input=packet.tobytes(), check=True,
                       capture_output=True, timeout=45)
    out = np.frombuffer(p.stdout, np.float32).reshape(400, 417)
    if not np.isfinite(out).all() or p.stderr.strip(b"\x01") or len(p.stderr) > 2000:
        raise ValueError("invalid phase trace")
    return out, len(p.stderr)


def evaluate(previous, exe, profile, scene, delay, prior):
    data, normal, target = fixed(previous/"reference", profile, scene)
    primary = np.frombuffer(data, np.float32).reshape(400, 323)
    other = secondary(previous, profile, scene, delay) if delay else primary[:, 3:163]
    packet = np.column_stack((primary, other))
    output, capped = process(exe, packet)
    for section in (slice(3, 323), slice(323, 483)):
        changed = packet.copy()
        changed[250:, section] = 0
        if process(exe, changed)[0][:250].tobytes() != output[:250].tobytes():
            raise ValueError("noncausal output")
    a, b = (measure(x, target*32768, 0, 1) for x in (normal, output))
    if not delay:
        before, count = candidate(previous, data)
        if (before.tobytes() != output.tobytes() or capped != count or
                prior["candidate"] != b or prior["normal"] != a):
            raise ValueError("batch 33 mismatch")
    return dict(profile=profile, scene=scene, delay=delay, capped=capped,
                normal=a, candidate=b, met=compare(scene, a, b))


def run(paths):
    root = Path(__file__).resolve().parents[3]/"docs/research/frontend-evolution-v1"
    files = [(root/f"FE_F10_{n}.results.json").read_bytes() for n in ("33", "33N")]
    if [hashlib.sha256(data).hexdigest() for data in files] != [
            "2bf53dd62a7d6cc228dd4f5ac6f5eea5c1c1dc5111c3c2c1cef24d02034c3817",
            "6063be66cecb1428c7eb4bdaf2f88005d8b6db67632c9c9fd49f0ffc47ee3303"]:
        raise ValueError("prior changed")
    prior = json.loads(files[0])["development"]["rows"]
    negatives = json.loads(files[1])["rows"]
    rows = []
    for i, backend in enumerate(("MDF", "NLMS")):
        for folder in paths[i::2]:
            flags = (folder/"CMakeCache.txt").read_text().splitlines()
            if ("AP_AEC_BACKEND:STRING="+backend not in flags or
                    "AP_NS_ESTIMATOR:STRING=EMA" not in flags):
                raise ValueError("unexpected backend")
        exe = paths[i+2]/"f10_phase"
        check_bad(exe)
        for j, profile in enumerate(("call", "assistant")):
            for scene in ("echo", "jump", "tone", "double", "weak", "interference"):
                if scene == "interference":
                    record = negatives[2*i+j]
                else:
                    record, = [r for r in prior if (r["backend"], r["profile"], r["scene"])
                               == (backend, profile, scene)]
                delays = (-2, -1, 0, 1, 2) if scene in ("weak", "interference") else (0,)
                for delay in delays:
                    row = evaluate(paths[i], exe, profile, scene, delay, record)
                    rows.append(dict(backend=backend, **row))
    return dict(rows=rows, met=len(rows) == 56 and all(r["met"] for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs=4, type=Path, help="MDF33 NLMS33 MDF34 NLMS34")
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
