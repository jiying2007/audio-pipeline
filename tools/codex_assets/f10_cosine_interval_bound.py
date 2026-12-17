"""FE-F10-333. Offline necessary interval test for cosine decisions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_render_gate_trace import IDS, RATE, cases, deviation, digest, trace
from f10_interval_bound import recovery
from f10_snapshot_gate_bound import ARMS, index, read


def analyze(rows, base, full, reference, weak):
    result = {}
    for arm, pos in zip(ARMS, (0, 2)):
        target = []
        blocked = {}
        for k in sorted(rows):
            a, b, c = [v[k][arm]["total"]["delta_db"] for v in (base, full, reference)]
            if c < a:
                if b != c:
                    raise ValueError("target branch")
                target.append(k)
            reasons = [name for name, test in weak.items()
                       if test[k]["candidate"][arm]["error"] > test[k]["baseline"][arm]["error"]
                       or test[k]["rounding"][arm]["beyond"]]
            if b > a:
                reasons.append("recovery")
            if reasons:
                blocked[k] = reasons
        if len(target) != (4 if pos == 0 else 2):
            raise ValueError("target count")
        def score(k, tag):
            return rows[k][tag][pos][3]
        lo = min(score(k, tag) for k in target for tag in ("before", "after"))
        hi = max(score(k, tag) for k in target for tag in ("before", "after"))
        conflicts = [dict(key=k, score=score(k, "before"), reasons=reasons)
                     for k, reasons in blocked.items() if lo <= score(k, "before") <= hi]
        result[arm] = dict(target=target, low=lo, high=hi, conflicts=conflicts)
    a = result["single"]
    initial = [k for k in sorted(rows) if a["low"] <= rows[k]["before"][1][3] <= a["high"]]
    return dict(arms=result, first_repeated=initial,
                met=not initial and all(not t["conflicts"] for t in result.values()))


def main(original, probe, clean_pin, stress_pin, dry_run):
    programs = [original, probe, Path(str(probe)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "41c71fe9d64b0f6383a2a05250419d2b1b85b918f1c8588dbc349c9403740a3a",
            "4320c035c9367167533f39fad0af7b43c3bb19031a639e57ff4cd4a22eddcd8e",
            "8b7dacd4d51a36278040b10a536de5330ff07af74aaa86d274f50e59e62f1e10"]:
        raise ValueError("program drift")
    base = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    full = recovery(read(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"))
    reference = recovery(read(314, "55c9e0d1545598eb992b34f8b4a7ce05496c257975e9fc7983ad0adb570ed4ac"))
    clean = recovery(read(331, clean_pin))
    keys = set(base)
    stress = index(read(332, stress_pin)["rows"], keys)
    history = read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d")
    weak = {t: index(history[t]["rows"], keys) for t in ("pre", "early", "weak")}
    if any(set(d) != keys for d in (full, reference, clean)):
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(keys))

    def observe(job):
        k, data = job
        n = k[2]
        end = 200+n
        scaled = data.copy()
        scaled[end, 160:] = np.rint(data[end, 160:].astype(float)*.99)
        if digest(scaled.tobytes()) != stress[k]["digest"]:
            raise ValueError("input drift")
        x, before = trace(programs, data.tobytes(), n)
        y, after = trace(programs, scaled.tobytes(), n)
        if before[1] != after[1] or not np.array_equal(x[:, :end], y[:, :end]):
            raise ValueError("prefix")
        for arm, idx in zip(ARMS, (2, 4)):
            for audio, expected in ((x, clean[k][arm]["total"]["delta_db"]),
                                    (y, stress[k][arm]["candidate"])):
                if deviation(audio[0], audio[idx-1], audio[idx], slice(end, end+50))["delta_db"] != expected:
                    raise ValueError("replay drift")
        return dict(key=k, before=before, after=after)

    jobs = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for channel in (0, 1):
            data = np.column_stack((mic[region, channel].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype("=i2")
            jobs.extend(((case["case"], channel, n), data) for n in (1, 2, 3))
    with ThreadPoolExecutor(max_workers=4) as pool:
        entries = list(pool.map(observe, jobs))
    rows = index(entries, keys)
    for (i, channel, n), r in rows.items():
        other = rows[i, 1-channel, n]
        if any(r[t] != other[t] for t in ("before", "after")):
            raise ValueError("channel drift")
    result = analyze(rows, base, full, reference, weak)
    result["rows"] = entries
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("clean_pin")
    cli.add_argument("stress_pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(cli.parse_args())), allow_nan=False))
