"""FE-F10-327. Offline one-sided tolerance feasibility."""
import argparse
import json
import subprocess
from hashlib import sha256
from pathlib import Path

import numpy as np

from f10_cross_background_bank import (assess, basis, evidence, history, labels,
                                       mid, predictor, render, setups, sources)


def margins(programs, bank, queries):
    data = bank.tobytes() + queries.tobytes()
    results = [subprocess.run([p], input=data, stdout=subprocess.PIPE, timeout=90,
                              check=True).stdout for p in programs]
    if results[0] != results[1] or len(results[0]) != 8*len(queries):
        raise ValueError("margin mismatch")
    out = np.frombuffer(results[0], dtype=np.float64)
    for i in np.linspace(0, len(out)-1, 12, dtype=int):
        if out[i] != (queries[i]-bank).max(axis=1).min():
            raise ValueError("exhaustive mismatch")
    return out


def evaluate(base, center, coherence, probe, dry_run):
    programs = [probe, Path(str(probe)+"san")]
    arm = [base, Path(str(base)+"san")]
    if [sha256(p.read_bytes()).hexdigest() for p in programs+arm] != [
            "4aa4dfdd9f26c8c835d653bc59a996936122efea2cab6577c220c899d8f793e8",
            "552297f9e4eab006a6e38e2e7b79e28f120041fe3d689abc33ae1cdb50decba9",
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252"]:
        raise ValueError("program drift")
    for p in programs:
        if subprocess.run([p], input=b"x", timeout=5).returncode != 2:
            raise ValueError("short bank")
    models = [predictor(center, "257",
                        "e258a7c0522fccb3680dea4f2debea6e83735ccf14a5e4772fed480cf583d1d1",
                        "149f1af168aa3ad3357b3be6234a2521e811f3f27641720355a2c9463cffd794"),
              predictor(coherence, "319",
                        "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d")]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    prior = evidence("325.results", "97e8b6f441b5a576aec06419b41b10fcd301821d362afb4811f97bb0b4f708a2")["development"]["rows"]
    if dry_run:
        return dict(views=len(prior))
    load = sources()

    def score(i):
        pair, key = load(i)
        if key != inputs[i]["sha256"]:
            raise ValueError("identity")
        return history(np.column_stack([f(pair) @ np.array(m["weights"]) for f, m, _ in models]))

    train = {}
    for i, r in enumerate(inputs):
        if r["case"] == 13 and r["sha256"] not in train:
            lead = 1 if i < 136 else original[i-136]["lead"]
            train[r["sha256"]] = score(i)[labels(r["start"], lead)[0]]
    bank = np.concatenate(list(train.values()))
    if len(train) != 256 or bank.shape != (38656, 2, 100):
        raise ValueError("training coverage")
    scale = bank[:, :, 0].std(axis=0)
    if not np.all(scale > 0):
        raise ValueError("scale")

    def normalize(x):
        return (x/scale[None, :, None]).transpose(0, 2, 1).reshape(-1, 200)

    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    trials, query = [], []
    for old in prior:
        i = old["index"]
        pair, key = load(i)
        y, digest = render(arm, quiet, cal, pair)
        start = inputs[i]["start"]
        voice, post = labels(start, True)
        active = y[:, 160] != 0
        speech = np.flatnonzero(voice & active)
        if key in train or digest != key or speech.tolist() != old["speech"]:
            raise ValueError("split or mask")
        query.append(score(i)[np.r_[speech, post]])
        w = slice(start+16000, start+24000)
        trials.append((key, old, active[post], mid(y[:, :160].ravel()[w].astype(float)),
                       np.linalg.norm(mid(noise[w, 0])), -.5*mid(basis(pair, w.start, post))))
    out = margins(programs, normalize(bank), normalize(np.concatenate(query)))
    cuts = np.split(out, np.cumsum([len(x) for x in query])[:-1])
    shared = max(0., max(float(x[:-50].max()) for x in cuts))
    rows, unique = [], {}
    for (key, old, active, z, ref, steps), x in zip(trials, cuts):
        if not np.array_equal(x > 0, np.asarray(old["spans"]) < 100):
            raise ValueError("zero tolerance drift")
        local = max(0., float(x[:-50].max()))
        q = x[-50:]
        data = dict(local=local, post=q.tolist())
        for name, lower in (("individual", local), ("shared", shared)):
            allowed = active & (q > lower)
            low, db = assess(z, ref, steps*allowed[:, None])
            intervals = []
            points = np.unique(np.r_[lower, q[allowed]])
            for a, b in zip(points, points[1:]):
                select = active & (q > a)
                if select[:20].any() and assess(z, ref, steps*select[:, None])[1] >= 3:
                    intervals.append([float(a), float(b)])
            data[name] = dict(timely=bool(allowed[:20].any()), lower_ratio=low,
                              full_db=db, intervals=intervals)
        if unique.setdefault(key, data) != data:
            raise ValueError("alias")
        rows.append(dict(index=old["index"], **data))
    if len(unique) != 18 or len(rows) != 21:
        raise ValueError("coverage")
    groups = [v["shared"]["intervals"] for v in unique.values()]
    candidates = sorted({a for group in groups for a, _ in group})
    common = [t for t in candidates if all(any(a <= t < b for a, b in group) for group in groups)]
    summary = {}
    for name in ("individual", "shared"):
        values = [r[name] for r in unique.values()]
        summary[name] = dict(timely=sum(v["timely"] for v in values),
                             feasible=sum(bool(v["intervals"]) for v in values),
                             excluded=sum(v["lower_ratio"] > 1 or not v["timely"] for v in values))
    return dict(met=bool(common), common=common, scale=scale.tolist(), shared=shared,
                summary=summary, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "center", "coherence", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
