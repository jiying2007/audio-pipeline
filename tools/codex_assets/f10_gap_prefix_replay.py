"""FE-F10-401. Repeated-gap prefix with exact five-arm rendering oracle."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_grid_exactness import inputs
from f10_window_gain_pairs import summarize
from f10_window_grid import deviation, digest, paired, read


def evaluate(base, stream, prefix, pin, dry_run):
    programs = [base, stream, prefix, Path(str(prefix)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9f703cea97aa9933dac64ff100a7e6f58853ac2e501cc93e6bb9cac8b1b7fe47",
            "b98def262710a17d3b9b83159ad0534c302ddcc8d10b129f42b7d15858bf223f",
            "c1ea1865923c6196858179c780a2e84de0c9621d62f897242b4bbcf9ebb45a64"]:
        raise ValueError("program drift")
    frozen = read(400, pin)["double"]
    if frozen["mask"] != 1 or frozen["width"] != 48:
        raise ValueError("selection")
    anchors = {(r["percent"], tuple(r["key"])): r for r in frozen["rows"]}
    prior_levels = read(390, "b09347954dbc8a0953661317b7e814abc0c06042fa167683059af48b0559f5c0")["levels"]
    outputs = {(int(p), tuple(r["key"])): r for p, v in prior_levels.items() for r in v["rows"]}
    history = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    prior = [dict(r, percent=int(k)) for k in ("99", "101") for r in history[k]["rows"]]
    jobs = list(inputs(prior))
    keys = {(r["percent"], tuple(r["key"])) for r in prior}
    if len(jobs) != 96 or len(keys) != 96 or len(anchors) != 4 or set(outputs) != keys or not anchors.keys() <= keys:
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
            if raw[2] != raw[3] or digest(raw[1]) != outputs[pct, tuple(k)][which+"_output"]:
                raise ValueError("output drift")
            buffers = [np.frombuffer(buf, "=f4").reshape(5, 400, 160) for buf in raw[:3]]
            expected = buffers[1].copy()
            expected[4] = buffers[0][4]
            expected[4, end, :48] = buffers[1][4, end, :48]
            if expected.tobytes() != raw[2]:
                raise ValueError("write mask")
            a, b = [buffers[j].astype(float) for j in (0, 2)]
            if (not np.isfinite([a, b]).all() or not np.array_equal(a[[0, 1, 3]], b[[0, 1, 3]])
                    or not np.array_equal(a[2, :end], b[2, :end])
                    or not np.array_equal(a[4, :199], b[4, :199])
                    or not np.array_equal(a[:, end+5:end+50], b[:, end+5:end+50])):
                raise ValueError("controls")
            return a, b, digest(raw[2])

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
            if anchor and name == "double":
                if (scores[1]-scores[0] != anchor["recovery"]
                        or after["error"]-before["error"] != anchor["weak"] or beyond):
                    raise ValueError("anchor")
                matched = True
            result[name] = dict(base=scores[0], candidate=scores[1], original=ref["original"],
                                versus_342=scores[1]-ref["candidate"], flip=ref["flip"], baseline=before, weak=after, beyond=beyond,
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
    cli.add_argument("prefix", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
