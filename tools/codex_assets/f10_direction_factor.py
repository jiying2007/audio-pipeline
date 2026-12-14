"""FE-F10-226. Cross the frozen gain with the frozen correction vector."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from f10_freeze_projection import replay

import numpy as np

from f10_project_weak import IDS, RATE, REFERENCE, cases, paired, signals


def evaluate(probe, dry_run):
    programs = (probe, Path(str(probe)+"san"))
    expected = ["bb8ebe8916ea42c8c58f8260a7f45c7670194ff5f3c79d46f61c78d8b661d83e","e2112eb5f8eb7dce98f60b8ab49713abeefd24bac599c4969c2fc33e1a21d7e2"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != expected:
        raise ValueError("binary drift")
    frozen = REFERENCE.with_name("FE_F10_224.results.json").read_bytes()
    if hashlib.sha256(frozen).hexdigest() != "df90390e737adbc69c797c2b952778a8ce67a519a48e9c47cee33e8097473290":
        raise ValueError("anchor drift")
    previous = REFERENCE.with_name("FE_F10_225.results.json").read_bytes()
    if hashlib.sha256(previous).hexdigest() != "454b343b999fd811668de28c78af2c0aad9f359eb2c7fe0b966bbeb1bc8c5795":
        raise ValueError("gain evidence drift")
    locked = json.loads(previous)["development"]["rows"]
    prior = json.loads(frozen)["development"]["rows"]
    data = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())
    keys = {(r["case"], r["channel"], r["frames"]): r["input_sha256"] for r in data["stress"]["rows"]}
    weak = signals("weak")[2][32000:32800].reshape(5, 160)
    x = weak/32768.
    jobs = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            original = np.column_stack((mic[region, ch].reshape(-1, 160),
                                        ref[region].reshape(-1, 160))).astype(np.int16)
            raw = original.tobytes()
            for n in (1, 2, 3):
                key = (case["case"], ch, n)
                if hashlib.sha256(raw).hexdigest() != keys[key]:
                    raise ValueError("original input")
                mix = original.astype(float)
                mix[200+n:205+n, :160] += weak
                if not np.array_equal(mix, mix.astype(np.int16)):
                    raise ValueError("PCM range")
                jobs.append((key, raw, mix.astype(np.int16).tobytes()))
    if len(jobs) != 48:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(jobs))

    for p in programs:
        for size in (511999, 512001):
            replay(p, bytes(size), 1, 2)

    def trial(item):
        i, (key, raw, mix) = item
        anchor = prior[i]
        if list(key) != anchor["key"] or hashlib.sha256(mix).hexdigest() != anchor["mix"]:
            raise ValueError("paired input drift")
        case, ch, n = key
        end = 200+n
        data = replay(probe, raw+mix, n)
        if case == IDS[0] and not ch and data != replay(programs[1], raw+mix, n):
            raise ValueError("sanitizer")
        frames = np.frombuffer(data, "=f4").reshape(3, 5, 400, 481)
        gain, raw_e, direction, audio = np.split(frames, [1, 161, 321], axis=-1)
        if not np.isfinite(frames).all() or gain.min() < 0 or gain.max() > 1:
            raise ValueError("invalid trace")
        if (not np.array_equal(gain[0], gain[2]) or not np.array_equal(raw_e[1], raw_e[2])
                or not np.array_equal(direction[1], direction[2])):
            raise ValueError("gain intervention leaked")
        reconstructed = np.where(gain > 0, raw_e-gain*direction, raw_e)
        if reconstructed.tobytes() != audio.tobytes():
            raise ValueError("float32 reconstruction")
        result = dict(key=key)
        for label, arm in (("single", 2), ("double", 4)):
            region = slice(end, end+5)
            e = raw_e[:, arm, region]
            g = gain[:, arm, region]
            d = direction[:, arm, region]
            y = audio[:, arm, region].astype(float)
            baseline = e[1].astype(float)-e[0]
            if (paired(baseline, x) != anchor["baseline"][label]
                    or paired(y[1]-y[0], x) != anchor["candidate"][label]
                    or paired(y[2]-y[0], x) != locked[i][label]["locked"]):
                raise ValueError("historical drift")
            fixed = (e[1]-g[1:]*d[0]).astype(float)
            both = fixed[1]-y[0]
            residual = np.abs(both-baseline)
            ulp = np.spacing(np.abs(np.stack((fixed[1], y[0])).astype("=f4"))).astype(float).sum(0)
            if (residual > ulp).any():
                raise ValueError("rounding bound")
            base = anchor["baseline"][label]["error"]
            result[label] = dict(gain_only=locked[i][label]["change"],
                                 direction_only=paired(fixed[0]-y[0], x)["error"]-base,
                                 both=paired(both, x)["error"]-base,
                                 max_abs_rounding=float(residual.max()),
                                 changed_samples=int(np.count_nonzero(d[1] != d[0])))
        return result

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(trial, enumerate(jobs)))
    summary = {}
    for label, count in (("single", 10), ("double", 9)):
        values = [r[label] for r in results]
        old = [v for v in values if v["gain_only"] > 0]
        if len(old) != count:
            raise ValueError("historical failures")
        summary[label] = dict(losses=count, recovered=sum(v["both"] <= 0 for v in old),
                              direction_losses=sum(v["direction_only"] > 0 for v in values),
                              both_losses=sum(v["both"] > 0 for v in values),
                              worst=max(v["both"] for v in values))
    return dict(met=all(2*v["recovered"]>v["losses"] for v in summary.values()),
                summary=summary, rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
