"""FE-F10-321. Monotone two-score release bound on protected speech."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import numpy as np

from f10_release_transfer import assess, basis, evidence, labels, mid, render, setups, sources


def predictor(path, name, pin, result_pin):
    if sha256(path.read_bytes()).hexdigest() != pin:
        raise ValueError("feature drift")
    spec = importlib.util.spec_from_file_location("features"+name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    data = evidence(name+".results", result_pin)["development"]
    fold, = [r for r in data["folds"] if (r["train"], r["test"]) == (13, 5)]
    hard = {r["index"]: r for r in data["hard"]}
    if len(hard) != 21 or len(data["hard"]) != 21:
        raise ValueError("hard coverage")
    return module.features, fold, hard


def admissible(points, witnesses):
    # Equality is blocked too. A higher score on either axis alone is insufficient.
    return np.array([not np.any(np.all(witnesses >= p, axis=1)) for p in points])


def evaluate(base, center, coherence, dry_run):
    arm = [base, Path(str(base)+"san")]
    if [sha256(p.read_bytes()).hexdigest() for p in arm] != [
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252"]:
        raise ValueError("program drift")
    models = [predictor(center, "257",
                        "e258a7c0522fccb3680dea4f2debea6e83735ccf14a5e4772fed480cf583d1d1",
                        "149f1af168aa3ad3357b3be6234a2521e811f3f27641720355a2c9463cffd794"),
              predictor(coherence, "319",
                        "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d")]
    if models[0][2].keys() != models[1][2].keys():
        raise ValueError("case drift")
    toy = np.array([[1, 1], [0, 2]])
    if admissible(np.array([[1, 1], [0, 1], [1, 2], [2, 0]]), toy).tolist() != [False, False, True, True]:
        raise ValueError("dominance order")
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    if dry_run:
        return dict(views=len(models[0][2]))
    load = sources()
    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    trials = []
    for i in sorted(models[0][2]):
        pair, key = load(i)
        y, digest = render(arm, quiet, cal, pair)
        if digest != key or inputs[i]["sha256"] != key or inputs[i]["case"] != 5:
            raise ValueError("input drift")
        start = inputs[i]["start"]
        voice, post = labels(start, True)
        active = y[:, 160] != 0
        w = slice(start+16000, start+24000)
        z = mid(y[:, :160].ravel()[w].astype(float))
        ref = np.linalg.norm(mid(noise[w, 0]))
        steps = -.5*mid(basis(pair, w.start, post))
        scores = []
        for feature, model, hard in models:
            score = feature(pair) @ np.array(model["weights"])
            selected = active & (score > model["cutoff"])
            if (not np.isfinite(score).all() or int(selected[voice].sum()) != hard[i]["errors"]
                    or np.flatnonzero(selected[post]).tolist() != hard[i]["hits"]
                    or abs(assess(z, ref, steps*selected[post, None])[1]-hard[i]["full_db"]) > 1e-10):
                raise ValueError("frozen decision drift")
            scores.append(score)
        matrix = np.column_stack(scores)
        trials.append((i, matrix[active & voice], matrix[post], active[post], z, ref, steps))
    all_voice = np.concatenate([r[1] for r in trials])
    rows = []
    for i, local, post, active, z, ref, steps in trials:
        row = dict(index=i)
        for name, voice in (("shared", all_voice), ("individual", local)):
            allow = active & admissible(post, voice)
            single = active[:, None] & (post > voice.max(axis=0))
            if np.any(single & ~allow[:, None]):
                raise ValueError("single-score containment")
            low, db = assess(z, ref, steps*allow[:, None])
            row[name] = dict(hops=np.flatnonzero(allow).tolist(), lower_ratio=low, full_db=db,
                             excluded=bool(not allow[:20].any() or low > 1),
                             witness=bool(allow[:20].any() and db >= 3))
            if row[name]["excluded"] and row[name]["witness"]:
                raise ValueError("inconsistent bound")
        if not set(row["shared"]["hops"]) <= set(row["individual"]["hops"]):
            raise ValueError("cross-input containment")
        rows.append(row)
    summary = {}
    for name in ("shared", "individual"):
        values = [r[name] for r in rows]
        summary[name] = dict(any_frame=sum(bool(t["hops"]) for t in values),
                             timely=sum(bool(t["hops"] and t["hops"][0] < 20) for t in values),
                             excluded=sum(t["excluded"] for t in values),
                             witness=sum(t["witness"] for t in values))
    return dict(met=summary["individual"]["excluded"] > 0, summary=summary,
                witnesses=len(all_voice), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "center", "coherence"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
