"""FE-F10-258. Replay held-out decisions through the frozen C synthesis."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_motion_timing import measure, passed
from f10_spatial_drop import evidence, setups, sources


def checked_features(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != "e258a7c0522fccb3680dea4f2debea6e83735ccf14a5e4772fed480cf583d1d1":
        raise ValueError("feature drift")
    spec = importlib.util.spec_from_file_location("center257", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.features, module.labels


def run(arm, data, status=0):
    result = None
    for p in arm:
        r = subprocess.run([p], input=data, capture_output=True, timeout=30)
        if r.returncode != status or r.stderr or (result is not None and result != r.stdout):
            raise ValueError(("protocol or sanitizer", r.returncode, status))
        result = r.stdout
    if status and result:
        raise ValueError("partial output")
    return np.frombuffer(result, "=f4").reshape(-1, 330, 2, 161)


def encode(quiet, cal, pair, flags):
    header = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(331, 320)
    return header+b"".join(bytes([int(f)])+h.tobytes() for f, h in zip(np.r_[False, flags], hops))


def evaluate(probe, center, dry_run):
    arm = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in arm] != ["9f3c53e44b29a7fc1e2606af6a5605e887cd6852c3d73cbdb032ae39055940d2","691a68edef94c0ee062ec092e3d830c2194bd850974ff48e224fcc3e4746a024"]:
        raise ValueError("probe drift")
    features, labels = checked_features(center)
    prior = evidence("257.results", "149f1af168aa3ad3357b3be6234a2521e811f3f27641720355a2c9463cffd794")["development"]
    folds = {r["test"]: r for r in prior["folds"]}
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    mix = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    shift = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]["rows"]
    scores = evidence("178.results", "0eee4a369be9e47bbcb97015182d9364c398668c89f5b75f29a83ab470810eb4")["development"]["rows"]
    if len(inputs) != 648 or {(k, f["train"]) for k, f in folds.items()} != {(5, 13), (13, 5)}:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(inputs))
    load, setup = sources(), setups([])
    run(arm, b"x", 2)
    run(arm, bytes(660)+b"\x02", 4)
    run(arm, bytes(661), 5)
    rows, jobs, seen = [], [], {}
    for i, r in enumerate(inputs):
        case, start = r["case"], r["start"]
        pair, key = load(i)
        if key != r["sha256"]:
            raise ValueError("input")
        lead, kind, scale = (1, 1, .5) if i < 136 else (
            mix[i-136]["lead"], ("original", "mid").index(mix[i-136]["kind"]), mix[i-136]["scale"])
        ref = shift[i]["scores"] if i < 136 else scores[i-136]
        if key in seen:
            if seen[key] != (case, start, ref):
                raise ValueError("duplicate drift")
            continue
        seen[key] = case, start, ref
        quiet, cal, _, noise, _, voices = setup[case, lead]
        f = folds[case]
        flags = features(pair)@f["weights"] > f["cutoff"]
        speech, post = labels(start, lead)
        buf = encode(quiet, cal, pair, flags)
        if not rows and not jobs:
            cut = pair.copy()
            cut[210*160:] = 0
            prefix = encode(quiet, cal, cut, features(cut)@f["weights"] > f["cutoff"])
            a, b, c = run(arm, buf+prefix+buf)
            if not np.array_equal(a, c) or not np.array_equal(a[:209], b[:209]):
                raise ValueError("reset or future")
        jobs.append((buf, i, case, start, pair, noise, scale*voices[kind], ref, flags, speech, post))
        if len(jobs) < 8 and len(seen) < 640:
            continue
        outputs = run(arm, b"".join(job[0] for job in jobs))
        if len(outputs) != len(jobs) or not np.isfinite(outputs).all():
            raise ValueError("audio")
        for job, audio in zip(jobs, outputs):
            _, idx, k, onset, pcm, bg, voice, baseline, vote, v, p = job
            old, new = audio[:, 0], audio[:, 1]
            mask = old[:, 160] != 0
            selected = mask & vote
            if not np.array_equal(old[:, 160], new[:, 160]):
                raise ValueError("mask drift")
            changed = np.any(old[:, :160] != new[:, :160], axis=1)
            if np.any(changed & ~(selected | np.r_[False, selected[:-1]])):
                raise ValueError("unexpected change")
            a, b = [measure(y, pcm, bg, onset, voice) for y in (old, new)]
            if a != baseline:
                raise ValueError(("score drift", idx))
            w = slice(onset+16000, onset+24000)
            rows.append(dict(index=idx, case=k, proposed=bool(vote[p[:20]].any()),
                             hit=bool(selected[p[:20]].any()), alarm=bool(vote[v].any()),
                             error=bool(selected[v].any()), after=b, before=a,
                             changed=bool(np.any(old[:, :160].ravel()[w] != new[:, :160].ravel()[w]))))
        jobs.clear()
    if jobs or len(rows) != 640:
        raise ValueError("deduplication")
    summary = {}
    for k, f in folds.items():
        group = [r for r in rows if r["case"] == k]
        counts = {s: sum(r[s] for r in group) for s in ("alarm", "proposed", "hit", "error", "changed")}
        if (len(group) != f["views"] or counts["alarm"] != f["false_views"]
                or len(group)-counts["proposed"] != f["misses"]):
            raise ValueError("frozen decisions")
        a, b = [np.array([passed(r[t]) for r in group]) for t in ("before", "after")]
        summary[k] = dict(**counts, views=len(group), gained=(~a & b).sum(0).tolist(),
                          lost=(a & ~b).sum(0).tolist(), before=a.sum(0).tolist(), after=b.sum(0).tolist(),
                          new_hits=sum(int(r["proposed"] and not x and y)
                                       for r, x, y in zip(group, a[:, 3], b[:, 3])))
    met = summary[13]["new_hits"] > 0 and all(not s["error"] and not any(s["lost"]) for s in summary.values())
    return dict(met=met, summary=summary, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("center", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
