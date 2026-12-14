"""FE-F10-138. Reference-only erasures coincident with weak near-end onset."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests/research/f10_reference"))
from rolling_path import packed
from short_path import compare, evidence, measure, signals

FRAME = np.dtype([("audio", "=f4", (4, 160)), ("shadow", "=f8", 160), ("active", "=f8")])
ARMS = {"normal": 0, "parent": 2, "candidate": 3}


def run(exe, profile, data):
    p = subprocess.run([exe, profile], input=data, timeout=40, capture_output=True, check=True)
    y = np.frombuffer(p.stdout, FRAME).reshape(400)
    if (p.stderr or not np.isfinite(y["audio"]).all() or not np.isfinite(y["shadow"]).all()
            or not np.isin(y["active"], (0, 1)).all()):
        raise ValueError("stream protocol")
    energy = (y["audio"].astype(float)**2).sum(axis=2)
    if np.any(energy[:, 3] > energy[:, 0]*10**.03):
        raise ValueError("frame ceiling")
    return y


def assess(root, san, dry):
    source = evidence("113.results", "b665b174019f2e611aa8516b9f3a675cf967507023eb6c04931e0d43da980561")
    hashes = {Path(path).parent.name: sha for sha, path in
              (line.split() for line in source["stream_hashes"].splitlines())}
    old = evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    controls = {(r["backend"], r["profile"], r["scene"]): r for r in old["development"]["rows"]
                if r["scene"] in ("echo", "weak")}
    rows = []
    for backend in ("MDF", "NLMS"):
        name = backend.lower()+("san" if san else "")
        exe = root/name/"f10_stream"
        if hashlib.sha256(exe.read_bytes()).hexdigest() != hashes[name]:
            raise ValueError("probe identity")
        if dry:
            continue
        for profile in ("call", "assistant"):
            prefixes = {}
            for n in (0, 1, 2, 3, 10, 100):
                entry = dict(backend=backend, profile=profile, frames=n)
                outputs = {}
                for scene in ("echo", "weak"):
                    mic, ref, x = signals(scene)
                    ref[32000:32000+160*n] = 0
                    data = packed(mic, ref)
                    y = run(exe, profile, data)
                    prefix = (data[:200*640], y[:200].tobytes())
                    if prefix != prefixes.setdefault("common", prefix):
                        raise ValueError("prefix drift")
                    outputs[scene] = y["audio"].astype(float)
                    scores = {k: measure(outputs[scene][:, i], x, 0, 1) for k, i in ARMS.items()}
                    if not n:
                        old_row = controls.pop((backend, profile, scene))
                        if any(scores[k] != old_row[k] for k in ARMS):
                            raise ValueError("intact score drift")
                    entry[scene] = dict(scores, met=compare(scene, scores["normal"], scores["candidate"]),
                                        input_sha256=hashlib.sha256(data).hexdigest(),
                                        output_sha256=hashlib.sha256(y.tobytes()).hexdigest(),
                                        changes=int(y["active"].sum()))
                diff = outputs["weak"]-outputs["echo"]
                entry["paired"] = {k: measure(diff[:, i], x, 0, 1) for k, i in ARMS.items()}
                target = x.reshape(400, 160)[200:210]/32768
                entry["trace"] = {}
                for arm, i in ARMS.items():
                    a = diff[201:211, i]
                    b = outputs["echo"][201:211, i]
                    entry["trace"][arm] = dict(
                        projection=((a*target).sum(1)/(target**2).sum(1)).tolist(),
                        relative_error=(((a-target)**2).sum(1)/(target**2).sum(1)).tolist(),
                        echo_power=(b**2).mean(1).tolist())
                rows.append(entry)
    if dry:
        return dict(controls=len(controls), probes=2)
    if len(rows) != 24 or controls:
        raise ValueError("coverage")
    return dict(met=all(r[s]["met"] for r in rows for s in ("echo", "weak")), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(assess(args.root, args.san, args.dry_run), allow_nan=False))
