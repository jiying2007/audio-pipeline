"""FE-F10-256. Optimistic protected-speech threshold feasibility per input."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_release_transfer import (assess, basis, evidence, features, labels, mid,
                                  render, setups, sources)


def evaluate(base, dry_run):
    arm = [base, Path(str(base)+"san")]
    pins = ["62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in arm] != pins:
        raise ValueError("program drift")
    prior = evidence("255.results", "1e0f25ac7c0cc42e2bc820a67e2541d0fade48c058e4b8f6cb45fbe7e2ab6b74")["development"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    fold, = [r for r in prior["folds"] if r["train"] == 13 and r["test"] == 5]
    if len(prior["hard"]) != 21 or len(fold["weights"]) != 16:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(prior["hard"]))
    load = sources()
    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    trials = []
    for r in prior["hard"]:
        i = r["index"]
        pair, key = load(i)
        output, digest = render(arm, quiet, cal, pair)
        if key != digest or key != inputs[i]["sha256"]:
            raise ValueError("identity")
        start = inputs[i]["start"]
        voice, post = labels(start, True)
        score = features(pair) @ np.array(fold["weights"])
        active = output[:, 160] != 0
        protected = voice & active
        release = active & (score > fold["cutoff"])
        if (int(release[voice].sum()) != r["errors"]
                or np.flatnonzero(release[post]).tolist() != r["hits"]):
            raise ValueError("decision drift")
        j = int(np.argmax(np.where(protected, score, -np.inf)))
        if not protected[j]:
            raise ValueError("no protected speech")
        w = slice(start+16000, start+24000)
        z = mid(output[:, :160].ravel()[w].astype(float))
        ref = np.linalg.norm(mid(noise[w, 0]))
        steps = -.5*mid(basis(pair, w.start, post))
        if abs(assess(z, ref, steps*release[post, None])[1]-r["full_db"]) > 1e-10:
            raise ValueError("model drift")
        trials.append((i, j, score[j], score[post], active[post], z, ref, steps))
    global_cap = max(t[2] for t in trials)
    rows = []
    for i, j, cap, score, active, z, ref, steps in trials:
        row = dict(index=i, voice_witness=j, local_cap=cap)
        for name, cutoff in (("shared", global_cap), ("individual", cap)):
            allowed = active & (score > cutoff)
            low, db = assess(z, ref, steps*allowed[:, None])
            row[name] = dict(hops=np.flatnonzero(allowed).tolist(), lower_ratio=low,
                             full_db=db, excluded=bool(not allowed[:20].any() or low > 1))
        if not set(row["shared"]["hops"]).issubset(row["individual"]["hops"]):
            raise ValueError("containment")
        rows.append(row)
    excluded = {k: sum(r[k]["excluded"] for r in rows) for k in ("shared", "individual")}
    return dict(met=excluded["individual"] > 0, global_cap=global_cap, excluded=excluded, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
