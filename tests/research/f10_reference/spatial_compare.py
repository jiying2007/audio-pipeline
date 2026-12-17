"""ONLINE-20. Verify C processing against ONLINE-19 without writing PCM."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from meeting_transfer import clips
from online import (RATE, REFERENCE, activity, cases, estimate, observation, powers,
                    run, score, spectrum)

RECORD = np.dtype([("active", "u1"), ("hop", "=f4", (160, 2))])


def encode(x, flags, quiet):
    frames = np.pad(x, ((0, 160), (0, 0))).reshape(-1, 160, 2)
    if len(frames) != len(flags) or quiet.shape != (161,):
        raise ValueError("bad stream geometry")
    records = np.empty(len(flags), RECORD)
    records["active"] = flags
    records["hop"] = frames
    return quiet.astype("=f4").tobytes()+records.tobytes()


def checks(program):
    size = int(subprocess.check_output([program, "--self-test"]))
    if size > 65536:
        raise ValueError("state budget exceeded")
    q = bytes(644)
    for data, rc in [(b"", 2), (q, 7), (q+bytes(1280), 3), (q+b"\x02"+bytes(1280), 4),
                     (np.float32(np.nan).tobytes()+q[4:], 2),
                     (q+b"\x01"+np.float32(np.inf).tobytes()+bytes(1276), 4)]:
        p = subprocess.run([program], input=data, capture_output=True)
        if p.returncode != rc or p.stdout:
            raise ValueError(f"rejection mismatch {rc} vs {p.returncode}")
    return size


def process(programs, x, flags, quiet):
    raw = encode(x, flags, quiet)
    outputs = [subprocess.check_output([p], input=raw, timeout=30) for p in programs]
    if outputs[0] != outputs[1]:
        raise ValueError("backend mismatch")
    y = np.frombuffer(outputs[0], "=f4").reshape(len(flags), 160)[1:].astype(float).ravel()
    if not np.isfinite(y).all():
        raise ValueError("invalid C output")
    return y


def compare(programs, x, flags, quiet, calibrated=None):
    y = process(programs, x, flags, quiet if calibrated is None else calibrated)
    ref = run(x, flags, quiet, "mean")
    err = float(np.max(abs(y-ref)))
    return y, dict(max_abs=err, numerical=err <= .1)


def synthetic(programs):
    rng = np.random.RandomState(2020)
    x = rng.randint(-30000, 30001, (160*310, 2)).astype(float)
    flags = np.ones(311, bool)
    flags[213:222] = False
    impulse = np.zeros_like(x)
    impulse[159:161, 0] = [32767, -32768]
    quiet = np.zeros(161)
    result = {}
    for name, pair in (("silence", np.zeros_like(x)), ("impulse", impulse), ("independent", x),
                       ("same", x[:, [0,0]]), ("opposite", x[:, [0,0]]*[1,-1])):
        y, result[name] = compare(programs, pair, flags, quiet)
        altered = pair.copy()
        altered[180*160:] = 0
        if not np.array_equal(y[:179*160], process(programs, altered, flags, quiet)[:179*160]):
            raise ValueError("future input changed prefix")
        if not np.array_equal(y[213*160:221*160], pair[213*160:221*160, 0]):
            raise ValueError("stale synthesis tail")
    return result


def mixed(programs, motion, flags, quiet, near, lag, expected, calibrated=None):
    x = motion+np.column_stack((near, np.pad(near, (lag, 0))[:RATE]))
    y, row = compare(programs, x, flags, quiet, calibrated)
    delta = score(y, near)-score(x[:, 0].copy(), near)
    row.update(delta=delta, db_error=abs(delta-expected), met=bool(delta >= -.3))
    row["numerical"] &= bool(row["db_error"] <= .001 and row["met"] == (expected >= -.3))
    return row


def evaluate(programs, ami, calibrate=None):
    reference = json.loads(REFERENCE.with_name("FE_F10_19.results.json").read_text())
    sizes = [checks(p) for p in programs]
    synth = synthetic(programs)
    if ami is None:
        return dict(size=sizes, synthetic=synth)
    records = {c["case"]:(path, mic.astype(float, order="F"))
               for c, path, mic, _ in cases((1, 2, 5, 9, 10, 13))}
    sources = {i["meeting"]+"."+i["agent"]:v for i,v in clips(ami)}
    dev, external = [], []
    for k in (5, 13):
        folder, mic = records[k]
        stationary = records[k-4][1][4*RATE:5*RATE]
        quiet = estimate(observation(stationary, spectrum, "mean"), "mean")
        calibrated = calibrate(stationary) if calibrate else None
        for key, start, voice in (("primary", 5, 8), ("alternate", 4, 9)):
            control, = [r for r in reference["motion"][key] if r["case"] == k]
            flags = activity(folder, start)
            motion = mic[start*RATE:(start+1)*RATE]
            y, row = compare(programs, motion, flags, quiet, calibrated)
            drop = 10*np.log10(powers(motion[:, 0])/powers(y))
            expected = np.array(control["attenuation_db"])
            error = float(np.max(abs(drop-expected)))
            row.update(case=k, window=key, attenuation_db=drop.tolist(), db_error=error,
                       met=bool(min(drop) >= 3), injections=[])
            row["numerical"] &= error <= .001 and np.array_equal(drop>=3, expected>=3)
            near = records[k-3][1][voice*RATE:(voice+1)*RATE, 0]
            trials = [dict(lag=0, scale=s, delta_si_sdr_db=d)
                      for s,d in zip((1,.5), control["delta_si_sdr_db"])] + control["sensitivity"]
            for t in trials:
                inj = mixed(programs, motion, flags, quiet, near*t["scale"], t["lag"],
                            t["delta_si_sdr_db"], calibrated)
                inj.update(lag=t["lag"], scale=t["scale"])
                row["injections"].append(inj)
            dev.append(row)
            if key != "primary":
                continue
            for r in reference["external"]["rows"]:
                if r["case"] != k:
                    continue
                x = sources[r["source"]][:RATE]
                v = np.rint(r["peak"]*x/np.max(abs(x)))
                pair = motion + np.column_stack((v, np.pad(v, (r["lag"], 0))[:RATE]))
                if hashlib.sha256(pair.astype("<i2").tobytes()).hexdigest() != r["sha256"]:
                    raise ValueError("external input changed")
                out = mixed(programs, motion, flags, quiet, v, r["lag"], r["mean"]["delta"], calibrated)
                out.update({f:r[f] for f in ("case", "source", "lag", "peak")})
                external.append(out)
    rows = list(synth.values())+dev+external+[i for d in dev for i in d["injections"]]
    if len(rows) != 177 or len(external) != 144:
        raise ValueError("coverage mismatch")
    return dict(size=sizes, synthetic=synth, development=dev, external=external,
                numerical=all(r["numerical"] for r in rows), max_abs=max(r["max_abs"] for r in rows),
                max_db_error=max(r.get("db_error", 0) for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mdf", type=Path)
    parser.add_argument("nlms", type=Path)
    parser.add_argument("--ami", type=Path)
    args = parser.parse_args()
    builds = [args.mdf, args.nlms]
    for b, backend in zip(builds, ("MDF", "NLMS")):
        if "AP_AEC_BACKEND:STRING="+backend not in (b/"CMakeCache.txt").read_text().splitlines():
            raise ValueError("backend mismatch")
    print(json.dumps(evaluate([b/"f10_spatial" for b in builds], args.ami), allow_nan=False))
