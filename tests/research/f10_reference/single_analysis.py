"""FE-F10-35. Check the single-bin implementation against registered phase outputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from adapt_hold import measure
from phase_analysis import check_bad, fixed, process, secondary


def run(paths):
    evidence = Path(__file__).resolve().parents[3]/"docs/research/frontend-evolution-v1/FE_F10_34.results.json"
    data = evidence.read_bytes()
    if hashlib.sha256(data).hexdigest() != "a34a88ff02a6632759b368f355f0ea22d5b10ebcbc1d1d784bc46930f194014c":
        raise ValueError("unexpected phase results")
    rows = json.loads(data)["development"]["rows"]
    errors = {}
    for i, backend in enumerate(("MDF", "NLMS")):
        for folder in paths[i::2]:
            flags = (folder/"CMakeCache.txt").read_text().splitlines()
            if ("AP_AEC_BACKEND:STRING="+backend not in flags or
                    "AP_NS_ESTIMATOR:STRING=EMA" not in flags):
                raise ValueError("unexpected build")
        program = paths[i+4]/"f10_single"
        check_bad(program)
        values = subprocess.check_output([paths[i+4]/"f10_bins"], text=True, timeout=20)
        errors[backend] = [float(v) for v in values.split()]
        if len(errors[backend]) != 4 or not all(0 <= e <= 1e-5 for e in errors[backend]):
            raise ValueError("bin mismatch")
    hashes = []
    for row in rows:
        i = ("MDF", "NLMS").index(row["backend"])
        profile, scene, delay = row["profile"], row["scene"], row["delay"]
        data, baseline, target = fixed(paths[i]/"reference", profile, scene)
        primary = np.frombuffer(data, np.float32).reshape(400, 323)
        other = secondary(paths[i], profile, scene, delay) if delay else primary[:, 3:163]
        packet = np.column_stack((primary, other))
        program = paths[i+4]/"f10_single"
        old, count = process(paths[i+2]/"f10_phase", packet)
        out, capped = process(program, packet)
        if (old.tobytes() != out.tobytes() or count != capped or capped != row["capped"] or
                measure(baseline, target*32768, 0, 1) != row["normal"] or
                measure(out, target*32768, 0, 1) != row["candidate"]):
            raise ValueError(f"phase mismatch {profile} {scene} {delay}")
        for section in (slice(3, 323), slice(323, 483)):
            changed = packet.copy()
            changed[250:, section] = 0
            if process(program, changed)[0][:250].tobytes() != out[:250].tobytes():
                raise ValueError("future changed past")
        hashes.append(hashlib.sha256(out.tobytes()).hexdigest())
    return dict(errors=errors, hashes=hashes, acoustic_pass=sum(row["met"] for row in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=6, help="MDF NLMS pairs for 33, 34 and 35")
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))
