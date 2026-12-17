"""Unperturbed five-arm recovery and three weak-onset schedules."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_project_weak import IDS, RATE, cases, deviation, paired, run, signals
from f10_window_grid import digest, read
from repeat_gap import LENGTHS, REFERENCE, groups

ARMS = (("single", 2), ("double", 4))


def schedules(data, n, weak):
    end = 200+n
    for name, first in (("weak", end), ("early", 200), ("pre", 190)):
        mix = data.astype(float)
        mix[end:end+5, :160] += weak
        t = np.arange(32000-160*(end-first), 32000)/RATE
        mix[first:end, :160] += np.rint(750*np.sin(2*np.pi*(211*t+13*t**2))).reshape(-1, 160)
        if not np.array_equal(mix, mix.astype("=i2")):
            raise ValueError("PCM range")
        yield name, first, mix.astype("=i2").tobytes()


def evaluate(base, candidate, pin, dry_run):
    read(401, pin)
    san = Path(str(candidate)+"san")
    if [digest(p.read_bytes()) for p in (base, candidate, san)] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "b98def262710a17d3b9b83159ad0534c302ddcc8d10b129f42b7d15858bf223f",
            "c1ea1865923c6196858179c780a2e84de0c9621d62f897242b4bbcf9ebb45a64"]:
        raise ValueError("program drift")
    raw = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if digest(raw) != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("source pin")

    def index(rows):
        result = {(r["case"], r["channel"], r["frames"]): r for r in rows}
        if len(result) != 80 or len(rows) != 80:
            raise ValueError("views")
        return result

    sources = index(json.loads(raw)["stress"]["rows"])
    baseline = index(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea")["rows"])
    prior = index(read(343, "f93bc985aa2bf34231cc0e2707cf53ccd83a2955d752a30e33c5193301d900ba")["rows"])
    prior_weak = read(344, "cb23e3d099228177233af75ffbfa6a6f506f4c6fc69b9082e2b869c0adb784bd")
    anchors = {(label, tuple(r["key"])): r for label in ("weak", "early", "pre")
               for r in prior_weak[label]["rows"]}
    if len(anchors) != 144 or set(sources) != set(baseline) or set(sources) != set(prior):
        raise ValueError("coverage")
    if dry_run:
        return dict(views=80, pairs=144)
    for exe in (candidate, san):
        run(exe, b"", 4, 1)
        run(exe, bytes(255999), 2, 2)
        run(exe, bytes(256001), 2, 2)
    weak = signals("weak")[2][32000:32800].reshape(5, 160)
    x = weak/32768.
    jobs = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        w = slice(start, start+64000)
        for ch in (0, 1):
            data = np.column_stack((mic[w, ch].reshape(-1, 160), ref[w].reshape(-1, 160))).astype("=i2")
            for n in LENGTHS:
                key = case["case"], ch, n
                if digest(data.tobytes()) != sources[key]["input_sha256"]:
                    raise ValueError("clean input")
                jobs.append((key, data))
    if len(jobs) != 80 or {k for k, _ in jobs} != set(sources):
        raise ValueError("missing input")

    def trial(job):
        key, data = job
        case, ch, n = key
        end = 200+n
        audit = case == IDS[0] and ch == 0

        def render(buf):
            a, b = [run(p, buf, n) for p in (base, candidate)]
            if (not np.array_equal(a[[0, 1, 3]], b[[0, 1, 3]])
                    or not np.array_equal(a[2, :end], b[2, :end])
                    or not np.array_equal(a[4, :199], b[4, :199])
                    or not np.array_equal(a[:, end+5:], b[:, end+5:])):
                raise ValueError("controls")
            if audit and run(san, buf, n).tobytes() != b.tobytes():
                raise ValueError("sanitizer")
            return a, b

        a, b = render(data.tobytes())
        if audit:
            hidden = data.copy()
            hidden[200:end, 160:] = 123
            hidden[end+1:] = 0
            if not np.array_equal(b[2:, :end+1], run(candidate, hidden.tobytes(), n)[2:, :end+1]):
                raise ValueError("causality")
        result = dict(case=case, channel=ch, frames=n, schedules={})
        for label, arm in ARMS:
            scores = {}
            for region, lo, hi in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                score = [deviation(y[0], y[arm-1], y[arm], slice(end+lo, end+hi)) for y in (a, b)]
                if score[0] != baseline[key][label][region]:
                    raise ValueError("baseline score")
                scores[region] = score[1]
            db = scores["total"]["delta_db"]
            old = baseline[key][label]["total"]["delta_db"]
            hist = prior[key][label]["total"]["delta_db"]
            result[label] = dict(**scores, recovery=db-old, vs343=db-hist, target=hist < old)
        if n <= 3:
            w = slice(end, end+5)
            for name, first, buf in schedules(data, n, weak):
                anchor = anchors[name, key]
                if digest(buf) != anchor["mix"]:
                    raise ValueError("mixed input")
                u, v = render(buf)
                if not np.array_equal(a[:, :first], u[:, :first]) or not np.array_equal(b[:, :first], v[:, :first]):
                    raise ValueError("prefix")
                result["schedules"][name] = scores = {}
                for label, arm in ARMS:
                    before, after = u[arm, w]-a[arm, w], v[arm, w]-b[arm, w]
                    old, new = paired(before, x), paired(after, x)
                    if old != anchor["baseline"][label]:
                        raise ValueError("weak baseline")
                    bound = np.spacing(np.abs(np.stack((v[arm, w], b[arm, w]))).astype("=f4")).astype(float).sum(0)
                    scores[label] = dict(weak=new["error"]-old["error"],
                                         vs344=new["error"]-anchor["candidate"][label]["error"],
                                         beyond=int((np.abs(after-before) > bound).sum()))
        return result

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs))
    summary = {}
    for label, _ in ARMS:
        values = [r[label] for r in rows]
        onset = {}
        for name in ("weak", "early", "pre"):
            data = [r["schedules"][name][label] for r in rows if r["frames"] <= 3]
            onset[name] = dict(loss=sum(r["weak"] > 0 for r in data), worse344=sum(r["vs344"] > 0 for r in data),
                               beyond=sum(r["beyond"] for r in data))
        counts = dict(groups=sum(g["met"] for g in groups(rows, label)),
                      retained=sum(bool(r["target"] and r["recovery"] < 0) for r in values),
                      worse=sum(bool(r["recovery"] > 0) for r in values),
                      worse343=sum(bool(r["vs343"] > 0) for r in values))
        met = (counts["groups"] == 10 and counts["retained"] == (4 if label == "single" else 2)
               and not counts["worse"] and not counts["worse343"]
               and all(not (r["loss"] or r["beyond"]) for r in onset.values()))
        summary[label] = dict(**counts, onset=onset, met=met)
    return dict(rows=rows, summary=summary)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
