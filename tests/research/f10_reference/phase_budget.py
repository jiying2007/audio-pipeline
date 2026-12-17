"""FE-F10-42. Offline quadrature bound and full-length reference audit."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from power_analysis import ROOT, candidate, fixed, limit, measure
from rpm import pcm
from transfer import cases, read_rows


def timing(case, folder):
    meta = json.loads((folder/"session.json").read_text())
    delay = int(meta["ref_delay_samples"])
    raw = pcm(folder/"ref_raw.wav", 2).astype(np.int32)
    used = pcm(folder/"ref_used.wav", 1).ravel()
    n = len(used)
    if delay < 0 or delay >= n or len(raw) < n:
        raise ValueError("unexpected capture geometry")
    frames = read_rows(folder, "frames.csv")
    rows = [r for r in frames if r["stage"] == "0"]
    end = 0
    for record in frames:
        if record["stage"] == "1":
            if int(record["file_sample_offset"]) != end:
                raise ValueError("output coverage gap")
            end += int(record["samples"])
    if end != n:
        raise ValueError("unexplained used-reference length")
    def field(key):
        return np.array([int(r[key]) for r in rows])
    at, size = field("file_sample_offset"), field("samples")
    if at[0] or at[-1]+size[-1] != len(raw) or np.any(np.diff(at) != size[:-1]):
        raise ValueError("unaligned input records")
    err = np.diff(field("input_pts_us"))-size[:-1]*1e6/16000
    result = dict(case=case["case"], samples=n, delay=delay, frames=len(rows),
                  unmatched_tail=len(raw)-n,
                  raw_active=bool(raw.any()), used_active=bool(used.any()),
                  identical=bool(np.array_equal(raw[:, 0], raw[:, 1])),
                  seq_breaks=int((np.diff(field("seq")) != 1).sum()),
                  epoch_changes=int((np.diff(field("epoch")) != 0).sum()),
                  pts_mismatches=int(np.count_nonzero(err)),
                  max_abs_pts_error_us=float(abs(err).max()),
                  mono_backwards=int((np.diff(field("mono_us")) < 0).sum()))
    for k, x in (("left", raw[:, 0]), ("right", raw[:, 1]), ("mean", raw.mean(axis=1))):
        result[k] = dict(zero=int(np.count_nonzero(x[:n] != used)),
                         delayed=int(np.count_nonzero(np.pad(x, (delay, 0))[:n] != used)))
    return result


def plane(x, q, y):
    x, q, y = (v.reshape(-1, 160) for v in (x, q, y))
    norm = np.linalg.norm(x, axis=1)
    if np.any(norm <= 0):
        raise ValueError("silent target")
    u = x/norm[:, None]
    v = q-u*(u*q).sum(axis=1)[:, None]
    length = np.linalg.norm(v, axis=1)
    if np.any(length <= 1e-10):
        raise ValueError("singular plane")
    v /= length[:, None]
    a, b = (u*y).sum(axis=1), (v*y).sum(axis=1)
    energy = norm@norm
    return dict(projection=norm@a/energy, rotated=norm@np.hypot(a, b)/energy,
                aligned=norm@np.linalg.norm(y, axis=1)/energy,
                angle_rad=np.arctan2(norm@b, norm@a))


def run(program, paths):
    t = np.arange(64000)/16000
    q = np.cos(2*np.pi*(211*t+13*t**2))
    unit = np.sin(2*np.pi*10*np.arange(160)/160)
    cosine = np.cos(2*np.pi*10*np.arange(160)/160)
    if abs(plane(unit, cosine, cosine)["rotated"]-1) > 1e-12 or plane(unit, cosine, unit*0)["aligned"]:
        raise ValueError("self-check failed")
    raw = (ROOT/"FE_F10_39.results.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "f771d3e911204b43d2c6970807707ead943bc5557afb11cb0ea0a53d5888f551":
        raise ValueError("evidence changed")
    rows = []
    for row in json.loads(raw)["development"]["rows"]:
        if row["scene"] != "weak":
            continue
        path = paths[("MDF", "NLMS").index(row["backend"])]
        data, base, x = fixed(path/"reference", row["profile"], "weak")
        peak, _ = candidate(path, data)
        y, _ = limit(program, base, peak[:, :160])
        if measure(y, x*32768, 0, 1) != row["candidate"] or measure(base, x*32768, 0, 1) != row["normal"]:
            raise ValueError("baseline mismatch")
        pole = np.exp(-2*np.pi*80/16000)
        hp = np.zeros_like(x)
        for i in range(1, len(x)):
            hp[i] = x[i]-x[i-1]+pole*hp[i-1]
        result = dict(backend=row["backend"], profile=row["profile"])
        for key, a, b in (("onset", 200, 210), ("late", 300, 399)):
            region = slice(160*a, 160*b)
            result[key] = {}
            for label, signal in (("hpf", hp[region]), ("candidate", y[a+1:b+1].astype(float)),
                                  ("normal", base[a+1:b+1].astype(float))):
                m = plane(x[region], q[region], signal)
                if label != "hpf" and abs(m["projection"]-row[label][key]["projection"]) > 1e-10:
                    raise ValueError("projection mismatch")
                result[key][label] = m
            freq = 211+26*(a+b)/200
            z = np.exp(-2j*np.pi*freq/16000)
            result[key]["filter_angle_rad"] = np.angle((1-z)/(1-pole*z))
        rows.append(result)
    if len(rows) != 4:
        raise ValueError("incomplete coverage")
    return dict(weak=rows, timing=[timing(c, f) for c, f, _, _ in cases(range(1, 17))])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("paths", type=Path, nargs=2)
    args = parser.parse_args()
    print(json.dumps(run(args.program, args.paths), allow_nan=False))
