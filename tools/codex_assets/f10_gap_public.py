"""FE-F10-151. Locked public evaluation only. No audio exports."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_gap_filter import filter_output, packet
from f10_gap_paths import digest
from f10_gap_voice import assess, evidence, measure, packed, run, signals
from short_path import clips, sources, windows


def recordings(ami, p808, arrays):
    lock = evidence("45_INPUTS", "a7c18f71234f9f871f99cd49f2db816d572f693234ea6243ef3228a2babe9fbf")
    data = {("P808", name): x for name, x in sources(p808)}
    data.update({("AMI", d["sha256"]): x for d, x in clips(ami)})
    data.update({("array", d["sha256"]): x[:, 0] for d, x in windows(ami, arrays, lock["audio"])
                 if x is not None})
    if len(data) != 22 or any(x.shape != (32000,) or not np.isfinite(x).all() for x in data.values()):
        raise ValueError("public inputs")
    return data


def replay(root, exe, backend, profile, n, target):
    mic, ref, _ = signals("echo")
    ref[32000:32000+160*n] = 0
    raw = packed(mic+target, ref)
    audio = run(root/backend.lower()/"f10_stream", profile, raw)["audio"]
    flags = np.zeros(400)
    flags[200:200+n] = 1
    prior = audio[:, 3]
    y = filter_output(exe, packet(prior, flags))
    mask = np.zeros(400, dtype=bool)
    mask[202:201+n] = True
    if prior[~mask].tobytes() != y[~mask].tobytes():
        raise ValueError("bypass drift")
    normal = audio[:, 0].astype(float)
    if np.any((y.astype(float)**2).sum(1) > (normal**2).sum(1)*10**.03):
        raise ValueError("frame ceiling")
    return normal, prior.astype(float), y.astype(float)


def full(y, target):
    x = target[32000:-160]/32768
    v = y[201:].ravel()
    return np.array([np.sum(x*v), np.sum((x-v)**2)])/np.sum(x*x)


def trial(root, exe, data, echo, record, n):
    key = record["backend"], record["profile"], n
    near = np.rint(record["peak"]*data[record["corpus"], record["clip"]])
    x = np.pad(near, (32000, 0))
    a, b, c = replay(root, exe, *key, x)
    if not n and np.max(abs(full(b, x)-full(a, x)-record["delta"])) > 1e-10:
        raise ValueError("53 control drift")
    e, f = echo[key]
    scores = [measure(z, x, 0, 1) for z in (a, b, c, b-e, c-f)]
    values = []
    for w in ("onset", "late"):
        normal, prior, out, p, q = (s[w] for s in scores)
        if "relative_error" not in normal:
            values.extend([None]*5)
        else:
            values.extend([prior["relative_error"]-normal["relative_error"],
                           out["relative_error"]-normal["relative_error"],
                           out["relative_error"]-prior["relative_error"],
                           q["relative_error"]-p["relative_error"],
                           out["projection"]-normal["projection"]])
    return values


def evaluate(root, exe, ami, p808, arrays, dry_run):
    assess(root, False, True)
    lock = evidence("150.results", "cc9cc4874cc613b9090890b363d7e1fc8b6cf80ec0926b6bbad8ed045b663b3a")
    if digest(exe.read_bytes()) != lock["verification"]["programs"][2]:
        raise ValueError("150 identity")
    old = evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    original = evidence("148.results", "3f8a9a05c41272b765914edc109a66a8f3fc47ef2375a34dfe53b61ee6f48c21")["development"]["paths"]["original"]
    data = recordings(ami, p808, arrays)
    records = old["evaluation"]["rows"]
    cases = (0, 1, 2, 3, 10, 100)
    if not original["met"] or len(records) != 176:
        raise ValueError("controls")
    if dry_run:
        return dict(inputs=len(data), views=len(records)*len(cases))
    echo = {}
    for r in original["rows"]:
        key = r["backend"], r["profile"], r["frames"]
        _, b, c = replay(root, exe, *key, np.zeros(64000))
        if digest(c.astype("=f4").tobytes()) != r["echo"]["sha256"]:
            raise ValueError("echo drift")
        echo[key] = b, c
    def evaluate_record(record):
        return [trial(root, exe, data, echo, record, n) for n in cases]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(evaluate_record, records))
    def passed(r, v):
        return (None not in v and max(v[1:4]+v[6:9]) <= 0 and
                (r["peak"] != 750 or v[9] >= .03))
    return dict(met=all(passed(r, v) for r, group in zip(records, rows) for v in group),
                order="53.evaluation.rows", cases=cases, windows=["onset", "late"],
                columns=["prior_error_vs_normal", "error_vs_normal", "error_vs_prior",
                         "paired_error_vs_prior", "projection_vs_normal"], rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "exe", "ami", "p808", "arrays"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
