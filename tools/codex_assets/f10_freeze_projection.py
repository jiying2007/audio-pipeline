"""FE-F10-225. Isolate the finite-difference effect of the output gain."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_project_weak import IDS, RATE, REFERENCE, cases, paired, signals


def replay(program, data, n, code=0):
    p = subprocess.run([program, str(n)], input=data, timeout=45, capture_output=True)
    if p.returncode != code or p.stderr or (code and p.stdout):
        raise ValueError("probe protocol")
    return p.stdout


def evaluate(probe, dry_run):
    programs = (probe, Path(str(probe)+"san"))
    expected = ["63c1dae66e4e60fbc1ff7a88cb6e8391bf5e9ce9721d372bf1006566d2027b5b","6af95de0dcef6303eb9d8588eb3498ced19dc6979e6830b889d84f256cf7d22c"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != expected:
        raise ValueError("binary drift")
    frozen = REFERENCE.with_name("FE_F10_224.results.json").read_bytes()
    if hashlib.sha256(frozen).hexdigest() != "df90390e737adbc69c797c2b952778a8ce67a519a48e9c47cee33e8097473290":
        raise ValueError("anchor drift")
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
        frames = np.frombuffer(data, "=f4").reshape(3, 5, 400, 161).astype(float)
        gain, audio = frames[..., 0], frames[..., 1:]
        if not np.isfinite(frames).all() or gain.min() < 0 or gain.max() > 1:
            raise ValueError("invalid trace")
        if (not np.array_equal(gain[0], gain[2])
                or not np.array_equal(frames[1, [0, 1, 3]], frames[2, [0, 1, 3]])
                or not np.array_equal(frames[1, :, :end], frames[2, :, :end])
                or not np.array_equal(audio[1, :, end+5:], audio[2, :, end+5:])):
            raise ValueError("intervention escaped")
        result = dict(key=key)
        for label, arm in (("single", 2), ("double", 4)):
            region = slice(end, end+5)
            diff = audio[1:, arm, region]-audio[0, arm, region]
            if paired(diff[0], x) != anchor["candidate"][label]:
                raise ValueError("original projection drift")
            base = anchor["baseline"][label]["error"]
            locked = paired(diff[1], x)
            result[label] = dict(original=anchor["candidate"][label]["error"]-base,
                                 change=locked["error"]-base, locked=locked,
                                 gains=gain[:2, arm, region].tolist(),
                                 per_hop=[[paired(v, w) for v, w in zip(row, x)] for row in diff])
        return result

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(trial, enumerate(jobs)))
    summary = {}
    for label in ("single", "double"):
        values = [r[label] for r in results]
        old = [r for r in values if r["original"] > 0]
        summary[label] = dict(losses=len(old), recovered=sum(r["change"]<=0 for r in old),
                              added=sum(r["change"]>0 and r["original"]<=0 for r in values))
    return dict(met=all(2*v["recovered"]>v["losses"] for v in summary.values()),
                summary=summary, rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
