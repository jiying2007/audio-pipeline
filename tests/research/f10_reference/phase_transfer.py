"""FE-F10-37. Validation-only AMI component injection on frozen spatial arms."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from meeting_transfer import clips
from phase_analysis import candidate, probe, process, signals


def capture(path, profile, near):
    mic, ref, _ = signals("echo")
    mic += near
    pair = np.column_stack((mic.reshape(400, 160), ref.reshape(400, 160)))
    if not np.isfinite(pair).all() or abs(pair).max() > 32767:
        raise ValueError("invalid mixture")
    return probe(path/"reference/f10_fixed", profile, pair.astype(np.int16).tobytes(), 483)


def evaluate(base, single, profile, near, prior):
    target = np.pad(near, (32000, 0))
    frames = capture(base, profile, target)
    x = near[:-160]/32768
    energy = np.sum(x*x)
    if energy <= 0:
        raise ValueError("missing near signal")

    def score(output):
        y = output[201:, :160].astype(float).ravel()
        return dict(projection=np.sum(x*y)/energy, relative_error=np.sum((y-x)**2)/energy)

    normal = score(frames[:, 323:])
    dt = int(frames[200:, 2].sum())
    if dt != prior["dt_frames"] or any(abs(normal[k]-prior["normal"][k]) > 1e-10 for k in normal):
        raise ValueError("baseline drift")
    original, count = candidate(base, frames[:, :323].tobytes())
    for delay in (-2, 0, 2):
        shift = np.pad(target, 2)[2-delay:2-delay+64000]
        second = capture(base, profile, shift) if delay else frames
        packet = np.column_stack((frames[:, :323], second[:, 3:163]))
        out, capped = process(single/"f10_single", packet)
        if not delay and (out.tobytes() != original.tobytes() or count != capped):
            raise ValueError("equal-delay drift")
        result = score(out)
        dp = result["projection"]-normal["projection"]
        de = result["relative_error"]-normal["relative_error"]
        yield dict(delay=delay, dt=dt, capped=capped, projection_delta=dp, error_delta=de,
                   outcome="better" if dp > 0 and de < 0 else
                   "equal" if dp == de == 0 else "worse" if dp < 0 and de > 0 else "mixed")


def run(folder, paths):
    file = Path(__file__).resolve().parents[3]/"docs/research/frontend-evolution-v1/FE_F10_19.results.json"
    data = file.read_bytes()
    if hashlib.sha256(data).hexdigest() != "12cf4e58ee30f849f5c265e29e50961847640d3ff526f17b3082732fc990478d":
        raise ValueError("source evidence changed")
    old = json.loads(data)["speech"]["ami"]
    controls = {(r["source"], r["peak"], r["backend"], r["profile"]): r for r in old}
    if len(controls) != 96 or len(old) != 96:
        raise ValueError("prior coverage")
    for i, path in enumerate(paths):
        backend = ("MDF", "NLMS")[i % 2]
        flags = (path/"CMakeCache.txt").read_text().splitlines()
        if ("AP_AEC_BACKEND:STRING="+backend not in flags or "AP_NS_ESTIMATOR:STRING=EMA" not in flags):
            raise ValueError("wrong build")
    rows = []
    for info, signal in clips(folder):
        if signal is None:
            raise ValueError("missing window")
        name = info["meeting"]+"."+info["agent"]
        for peak in (750, 3000):
            for i, backend in enumerate(("MDF", "NLMS")):
                for profile in ("call", "assistant"):
                    prior = controls.pop((name, peak, backend, profile))
                    for item in evaluate(paths[i], paths[i+2], profile, np.rint(peak*signal), prior):
                        rows.append(dict(clip_sha256=info["sha256"], peak=peak,
                                         backend=backend, profile=profile, **item))
    if controls or len(rows) != 288:
        raise ValueError("coverage drift")
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ami", type=Path)
    parser.add_argument("paths", nargs=4, type=Path, help="MDF33 NLMS33 MDF35 NLMS35")
    args = parser.parse_args()
    print(json.dumps(run(args.ami, args.paths), allow_nan=False))
