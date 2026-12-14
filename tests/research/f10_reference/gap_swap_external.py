"""FE-F10-40. Evaluation-only state interventions on locked EV2 input."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from gap_external import ROOT, audio, evaluate, load_lock, sha256_file
from gap_swap import LENGTHS, check, guarded, probe

FAR = ("aec-farend-singletalk", "aec-farend-singletalk-movement")


def reference(batch, digest):
    path = ROOT/f"docs/research/frontend-evolution-v1/FE_F10_{batch}.results.json"
    if sha256_file(path) != digest:
        raise ValueError("registered evidence changed")
    return json.loads(path.read_bytes())


def changed_db(value, zero):
    return float(10*np.log10(value/zero)) if value > 0 and zero > 0 else None


def run(build, corpus):
    ev2 = reference(15, "d6472de9c0a7d750a94a26d51ce68e21b435ebcca48e3fbd4feb84661621fe4a")["external"]
    old = reference(27, "e15e65d78f6adaf0149f4bfdd1d898c736528685e0d1c895b4966ad52ec31eb4")
    for name, digest in old["sha256"].items():
        if name.endswith(("gap_swap.c", "gap_swap.py", "ap_aec_nlms.c", "history.py")):
            if sha256_file(ROOT/name) != digest:
                raise ValueError("probe source drift")
    if sha256_file(build/"f10_swap") != "7c1e85e25c00701954592b1518b466091f00e43ba6927066962aeddbedae020c":
        raise ValueError("unexpected swap build")
    if sha256_file(build/"f10_energy") != ev2["executable_sha256"]:
        raise ValueError("unexpected energy build")
    if evaluate(build, corpus, .5) != ev2:
        raise ValueError("failed EV2 reproduction")
    cases = load_lock(ROOT/"validation/hosted_aec.datasets.lock.json")["cases"]
    controls = {(r["case"], r["frames"]): r for r in ev2["rows"]}
    rows = []
    for case in cases:
        folder = corpus/"cases"/case["id"]
        start = controls[case["id"], 1]["start"]
        data = np.column_stack([audio(folder/(k+".wav"), start, .5) for k in ("mic", "render")]).tobytes()
        intact, _ = guarded(build, data, "intact", 1, "energy")
        for length in LENGTHS:
            prior = controls.pop((case["id"], length))
            if hashlib.sha256(data).hexdigest() != prior["input_sha256"]:
                raise ValueError("mixture mismatch")
            arms = probe(build, data, length)
            check(arms, build, data, length, intact)
            row = dict(case=case["id"], far=case["scenario"] in FAR, frames=length)
            for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                error = arms[:, :3, a:b]-arms[:, 3:, a:b]
                power = np.mean(error**2, axis=(2, 3))
                original = prior[name]["candidate"]
                if power[0, 0] != original["pause"]:
                    raise ValueError("original error drift")
                db = [changed_db(v, original["zero"]) for v in power[0]]
                row[name] = dict(adaptive=power[0].tolist(), frozen=power[1].tolist(), adaptive_db=db)
            rows.append(row)
    if len(rows) != 35 or controls:
        raise ValueError("incomplete EV2")
    short = [r for r in rows if r["far"] and r["frames"] <= 3]
    if len(short) != 12:
        raise ValueError("missing short far-end case")
    counts = {}
    for mode in ("adaptive", "frozen"):
        diffs = [r["early"][mode][1]-r["early"][mode][2] for r in short]
        counts[mode] = dict(history=sum(d < 0 for d in diffs), ties=diffs.count(0),
                            weights=sum(d > 0 for d in diffs))
    return dict(rows=rows, groups=ev2["groups"], early_short=counts,
                trend=counts["adaptive"]["history"] > 6 and counts["frozen"]["history"] < 6)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("corpus", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.build, args.corpus), allow_nan=False))
