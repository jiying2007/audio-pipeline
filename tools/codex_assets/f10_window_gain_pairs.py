"""FE-F10-347. Signed return-level perturbations with sustained near speech."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_render_gate_trace import IDS, RATE, REFERENCE, cases, deviation, digest, trace
from f10_history_snapshot import paired
from f10_snapshot_gate_bound import ARMS, read


def evaluate(base, window, probe, pin, percent, channel, dry_run):
    programs = [window, probe, Path(str(probe)+"san")]
    if [digest(p.read_bytes()) for p in [base]+programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "0415b3614cc6ff9e6b1e7791c9014de4651aef807e50e158b44538252f0a6f1a",
            "f72193e7d8c6f807c18a83b861510801e9243ae51fd23c405a704781700c166e",
            "57eb649ed562476d7227a089e375b292d5882fe6876e545ee98c2e15be343a7f"]:
        raise ValueError("program drift")
    prior = {tuple(r["key"]): r for r in read(345, pin)["rows"]}
    events = {tuple(r["key"]): r for r in read(330, "d44021ebec3d01230dd4db815bd4a58d3a8c096f9e90f5eb6a9fcf0201aeab26")["rows"]}
    anchor = {(tuple(r["key"]), r["arm"]): r for r in read(342, "5382f367bf5e05448258462bdb67787fc31da4a195e5e62c5774cfc92ac5b2c3")["rows"]
              if r["onset"] == 160}
    raw = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if digest(raw) != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("input pin")
    pins = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
            for r in json.loads(raw)["stress"]["rows"]}
    jobs = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        w = slice(start, start+64000)
        data = np.column_stack((mic[w, channel].reshape(-1, 160), ref[w].reshape(-1, 160))).astype("=i2")
        for n in (1, 2, 3):
            key = case["case"], channel, n
            if digest(data.tobytes()) != pins[key]:
                raise ValueError("source drift")
            end = 200+n
            times = np.arange(32000-160*(end-160), 32800)/RATE
            chirp = np.rint(750*np.sin(2*np.pi*(211*times+13*times**2))).reshape(-1, 160)
            mix = data.astype(float)
            mix[160:end+5, :160] += chirp
            for arm in ARMS:
                if (key, arm) in anchor and digest(mix.astype("=i2").tobytes()) != anchor[key, arm]["mix"]:
                    raise ValueError("mix drift")
            clean = data.astype(float)
            changed = np.rint(clean[end, 160:]*(percent/100))
            clean[end, 160:] = mix[end, 160:] = changed
            if any(not np.array_equal(a, a.astype("=i2")) for a in (clean, mix)):
                raise ValueError("input range")
            jobs.append((key, clean.astype("=i2").tobytes(), mix.astype("=i2").tobytes(), chirp[-5:]/32768.))
    if len(jobs) != 24 or {j[0] for j in jobs} != {k for k in prior if k[1] == channel}:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs))

    def trial(job):
        k, clean, mix, x = job
        n = k[2]
        end = 200+n
        def render(buf):
            p = subprocess.run([base, str(n)], input=buf, capture_output=True, timeout=15, check=True)
            a = np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160).astype(float)
            b, ev = trace(programs, buf, n)
            if (p.stderr or not np.isfinite(a).all() or not np.array_equal(a[[0, 1, 3]], b[[0, 1, 3]])
                    or not np.array_equal(a[2, :end], b[2, :end]) or not np.array_equal(a[4, :199], b[4, :199])
                    or not np.array_equal(a[:, end+5:end+50], b[:, end+5:end+50])):
                raise ValueError("control drift")
            return a, b, ev
        a, b, ev = render(clean)
        u, v, me = render(mix)
        if (me != ev or ev[1] != events[k]["before"][1] or not np.array_equal(a[:, :160], u[:, :160])
                or not np.array_equal(b[:, :160], v[:, :160])):
            raise ValueError("signal-dependent gate or future dependency")
        if percent == 99 and (digest(clean) != prior[k]["digest"] or ev != events[k]["after"]):
            raise ValueError("low-level replay")
        row = dict(key=k, clean=digest(clean), mix=digest(mix), events=ev)
        for arm, i, j in (("single", 2, 0), ("double", 4, 2)):
            scores = [deviation(y[0], y[i-1], y[i], slice(end, end+50))["delta_db"] for y in (a, b)]
            if not np.isfinite(scores).all() or (percent == 99 and scores != [
                    prior[k][arm]["base"], prior[k][arm]["candidate"]]):
                raise ValueError("recovery drift")
            w = slice(end, end+5)
            old, new = u[i, w]-a[i, w], v[i, w]-b[i, w]
            diff = np.abs(new-old)
            bound = np.spacing(np.abs(np.stack((v[i, w], b[i, w]))).astype("=f4")).astype(float).sum(0)
            row[arm] = dict(base=scores[0], candidate=scores[1], original=prior[k][arm]["original_delta"],
                            flip=ev[j][-1] != events[k]["before"][j][-1],
                            baseline=paired(old, x), weak=paired(new, x), beyond=int((diff > bound).sum()))
        return row

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs))
    return dict(percent=percent, channel=channel, rows=rows)


def summarize(parts):
    result = {}
    for percent in (99, 101):
        rows = [r for p in parts if p["percent"] == percent for r in p["rows"]]
        keys = {tuple(r["key"]): r for r in rows}
        if len(rows) != 48 or len(keys) != 48 or any(
                r["events"] != keys[i, 1-c, n]["events"] for (i, c, n), r in keys.items()):
            raise ValueError("split")
        summary = {}
        for arm in ARMS:
            values = [r[arm] for r in rows]
            groups = [[r[arm]["candidate"] for r in rows if r["key"][1:] == [c, n]]
                      for c in (0, 1) for n in (1, 2, 3)]
            summary[arm] = dict(groups=sum(len(g) == 8 and min(g) <= -1 and max(g) <= .3 for g in groups),
                                retained=sum(t["original"] < 0 and t["candidate"] < t["base"] for t in values),
                                worse=sum(t["candidate"] > t["base"] for t in values),
                                flips=sum(t["flip"] for t in values),
                                weak_losses=sum(t["weak"]["error"] > t["baseline"]["error"] for t in values),
                                beyond=sum(t["beyond"] for t in values))
        result[percent] = dict(rows=rows, summary=summary, met=all(
            t["groups"] == 6 and t["retained"] == (4 if arm == "single" else 2)
            and not (t["worse"] or t["weak_losses"] or t["beyond"]) for arm, t in summary.items()))
    return dict(met=all(t["met"] for t in result.values()), levels=result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "window", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("percent", type=int, choices=(99, 101))
    cli.add_argument("channel", type=int, choices=(0, 1))
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
