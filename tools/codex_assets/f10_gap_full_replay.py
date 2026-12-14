"""FE-F10-390. Full paired reference-level stress on the frozen one-sample stream."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_grid_exactness import inputs
from f10_window_gain_pairs import summarize
from f10_window_grid import deviation, digest, paired, read


def evaluate(base, stream, pin, dry_run):
    programs = [base, stream, Path(str(stream)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9f703cea97aa9933dac64ff100a7e6f58853ac2e501cc93e6bb9cac8b1b7fe47",
            "b0c7e0f3ccbf7e2f609b503075df7e94939a0ae9ebf953e627c8bf4c5b929bed"]:
        raise ValueError("program drift")
    if read(389, pin)["good"]:
        raise ValueError("delay selection")
    small = read(387, "c553d75d0a71ffebee20a2a0c3f8da7cc2121f6cddc4e2a286856fe93cdc5f6f")["rows"]
    anchors = {(r["percent"], tuple(r["key"])): r for r in small}
    history = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    prior = [dict(r, percent=int(k)) for k in ("99", "101") for r in history[k]["rows"]]
    jobs = list(inputs(prior))
    keys = {(r["percent"], tuple(r["key"])) for r in prior}
    if len(jobs) != 96 or len(keys) != 96 or len(anchors) != 8 or not anchors.keys() <= keys:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(jobs), arms=2)

    def trial(job):
        row, clean, mix, x = job
        k, pct = row["key"], row["percent"]
        n = k[2]
        end = 200+n
        anchor = anchors.get((pct, tuple(k)))

        def render(data, which):
            if digest(data) != row[which]:
                raise ValueError("input drift")
            raw = []
            for program in programs:
                p = subprocess.run([program, str(n)], input=data, capture_output=True,
                                   timeout=15, check=True)
                if p.stderr:
                    raise ValueError("stderr")
                raw.append(p.stdout)
            if raw[1] != raw[2] or (anchor and digest(raw[1]) != anchor[which]):
                raise ValueError("output drift")
            a, b = [np.frombuffer(buf, "=f4").reshape(5, 400, 160).astype(float) for buf in raw[:2]]
            if (not np.isfinite([a, b]).all() or not np.array_equal(a[[0, 1, 3]], b[[0, 1, 3]])
                    or not np.array_equal(a[2, :end], b[2, :end])
                    or not np.array_equal(a[4, :199], b[4, :199])
                    or not np.array_equal(a[:, end+5:end+50], b[:, end+5:end+50])):
                raise ValueError("controls")
            return a, b, digest(raw[1])

        a, b, lo = render(clean, "clean")
        u, v, hi = render(mix, "mix")
        if not np.array_equal(a[:, :160], u[:, :160]) or not np.array_equal(b[:, :160], v[:, :160]):
            raise ValueError("prefix")
        result = dict(key=k, events=row["events"], clean_output=lo, mix_output=hi)
        matched = False
        for name, i in (("single", 2), ("double", 4)):
            ref = row[name]
            scores = [float(deviation(y[0], y[i-1], y[i], slice(end, end+50))["delta_db"]) for y in (a, b)]
            w = slice(end, end+5)
            old, new = u[i, w]-a[i, w], v[i, w]-b[i, w]
            before, after = paired(old, x), paired(new, x)
            if scores[0] != ref["base"] or before != ref["baseline"] or not np.isfinite(scores).all():
                raise ValueError("baseline")
            diff = np.abs(new-old)
            bound = np.spacing(np.abs(np.stack((v[i, w], b[i, w]))).astype("=f4")).astype(float).sum(0)
            beyond = int((diff > bound).sum())
            if anchor and ref["candidate"] != ref["base"]:
                if (anchor["db"] != scores[1] or after["error"]-before["error"] != anchor["weak"]
                        or anchor["beyond"] != beyond or anchor["changed"] != np.count_nonzero(diff)):
                    raise ValueError("anchor")
                matched = True
            result[name] = dict(base=scores[0], candidate=scores[1], original=ref["original"],
                                flip=ref["flip"], baseline=before, weak=after, beyond=beyond,
                                changed=int(np.count_nonzero(diff)))
        if bool(anchor) != matched:
            raise ValueError("anchor missing")
        return pct, result

    with ThreadPoolExecutor(max_workers=4) as pool:
        measured = list(pool.map(trial, jobs))
    result = summarize([dict(percent=p, rows=[r for k, r in measured if k == p]) for p in (99, 101)])
    for level in result["levels"].values():
        for row in level["rows"]:
            row["historical_events"] = row.pop("events")
            for name in ("single", "double"):
                row[name]["historical_flip"] = row[name].pop("flip")
        for group in level["summary"].values():
            group["historical_flips"] = group.pop("flips")
            for name, value in group.items():
                group[name] = int(value)
        level["met"] = bool(level["met"])
    result["met"] = bool(result["met"])
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("stream", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
