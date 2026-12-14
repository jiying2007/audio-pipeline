"""FE-F10-156. Reference alignment of residuals accepted after a path change."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_gap_paths import digest
from f10_voice_ceiling import compare, evidence, measure, packed, run, signals, wave

THRESHOLD = -np.expm1(-(np.log(160)+2*np.log(320))/160)


def match(residual, ref, i):
    # Output i uses pending from input i-1. The last available sample is 160*i-1.
    if i < 1 or i*160 > len(ref):
        raise ValueError("misaligned history")
    end = i*160
    segment = ref[max(0, end-479):end].astype(float)
    segment = np.pad(segment, (479-len(segment), 0))
    corr = np.correlate(segment, residual, "valid")[::-1]
    prefix = np.r_[0., np.cumsum(segment**2)]
    norm = (prefix[160:]-prefix[:-160])[::-1]*(residual@residual)
    values = np.divide(corr**2, norm, out=np.zeros_like(norm), where=norm > 0)
    k = int(values.argmax())
    return k, float(values[k])


def check():
    ref = np.random.RandomState(156).randint(-7000, 7001, 640)
    for lag in (0, 1, 319):
        r = -ref[320-lag:480-lag].astype(float)
        if match(r, ref, 3) != (lag, 1.) or match(r, ref[:480], 3) != (lag, 1.):
            raise ValueError("time alignment")
    if match(np.zeros(160), ref, 1) != (0, 0.):
        raise ValueError("zero residual")


def controls(root, san):
    old = evidence("154.results", "7ef646623e9c446509fd68c8b3f062247c97cba30226881877bae8b657e9089b")
    hashes = {Path(p).parent.name: h for h, p in
              (line.split() for line in old["driver_hashes"].splitlines()) if p.endswith("/f10_stream")}
    for backend in ("mdf", "nlms"):
        key = backend+("san" if san else "")
        if digest((root/key/"f10_stream").read_bytes()) != hashes[key]:
            raise ValueError("driver drift")
    return old["development"]["rows"]


def trace(root, san, dry_run):
    check()
    old = controls(root, san)
    if dry_run:
        return dict(views=len(old))
    previous = evidence("153.results", "a73d1af64f3a1662cbedb4517dbe230bc6b1f79dee1c0a011fbc817b8af026dd")["development"]["rows"]
    rows = []
    for r, prior in zip(old, previous):
        scene, hz = r["scene"], r["hz"]
        mic, ref, x = wave(hz) if hz else signals(scene)
        path = root/(r["backend"].lower()+("san" if san else ""))/"f10_stream"
        y = run(path, r["profile"], packed(mic, ref))
        normal, out = [measure(y["audio"][:, j], x, 0, 1) for j in (0, 3)]
        if normal != r["normal"] or out != r["out"] or compare(scene, normal, out) != r["met"]:
            raise ValueError("score drift")
        energy = (y["audio"].astype(float)**2).sum(2)
        limited = energy[:, 1] > energy[:, 0]*10**.03
        added = np.flatnonzero(~limited & (y["active"] == 1))
        if len(added) != prior["added"] or np.sum(added >= 301) != prior["late_added"]:
            raise ValueError("mask drift")
        stats = []
        for index in added:
            i = int(index)
            lag, value = match(y["shadow"][i-1], ref, i)
            stats.append(dict(frame=i, lag=lag, score=value, power=energy[i, 3]))
        scores = [s["score"] for s in stats]
        rows.append(dict(scene=scene, hz=hz, backend=r["backend"], profile=r["profile"],
                         count=len(stats), marked=sum(int(v > THRESHOLD) for v in scores),
                         maximum=max(scores, default=None), minimum=min(scores, default=None),
                         events=stats if scene == "jump" else []))
    return dict(met=len(rows) == 40 and all(
        r["marked"] == (r["count"] if r["scene"] == "jump" else 0) for r in rows),
        threshold=THRESHOLD, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(trace(**vars(cli.parse_args())), allow_nan=False))
