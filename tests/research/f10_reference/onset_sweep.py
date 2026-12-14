"""Fixed paired timing interventions. No search or parameter selection."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from two_bursts import RATE, activity, bands, cases, digest, evidence, fixtures, packed, score, variants


def render(exes, quiet, cal, pair):
    if not np.isfinite(pair).all() or abs(pair).max() > 32767:
        raise ValueError("mix")
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    payload = b"".join(bytes([1])+hop.tobytes() for hop in hops)
    data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()+payload
    raw = None
    for exe in exes:
        p = subprocess.run([exe], input=data, capture_output=True, timeout=30, check=True)
        if p.stderr or (raw is not None and p.stdout != raw):
            raise ValueError("build drift")
        raw = p.stdout
    frames = np.frombuffer(raw, "=f4").reshape(len(hops), 161)
    if not np.isfinite(frames).all() or not np.isin(frames[:, 160], [0, 1, 2]).all():
        raise ValueError("output")
    return frames[1:], hashlib.sha256(payload).hexdigest()


def measure(frames, pair, noise, start, voice):
    y = frames[:, :160].astype(float).ravel()
    region = slice(start, start+RATE)
    def attenuation(offset):
        w = slice(offset, offset+RATE//2)
        return (10*np.log10(bands(noise[w, 0])/bands(y[w]))).tolist()
    return dict(delta=score(y[region], voice)-score(pair[region, 0], voice),
                gap=attenuation(start-RATE//2), end=attenuation(start+RATE))


def assess(programs):
    if len(programs) != 4:
        raise ValueError("two builds per algorithm required")
    old = evidence("94.results", "ea912e8d833221af4a4d8eb02a5efb486d408d75db8ca6cfff804ed63d8fb700")["rows"]
    new = evidence("116.results", "6cb2a6834a0d65806e67b173ff42b86453d76284ebaf0e1b4bdd727528adcc99")["bursts"]["rows"]
    original = [{(r["case"], r["kind"], r["scale"], r["mode"]): r for r in rows}
                for rows in (old, new)]
    calibration = evidence("75.results", "c14663ff96f97ec93469bf576fb1a9358b3b9020d820223dab84e1e35e00dfe3")["development"]
    records = {c["case"]: (folder, raw) for c, folder, raw, _ in cases((5, 13))}
    windows = {(k, t): z for k, t, *z in fixtures()}
    rows = []
    for cal in calibration["calibration"]:
        k = cal["case"]
        folder, raw = records[k]
        noise = raw[4*RATE:4*RATE+330*160].astype(float)
        if (len(noise) != 330*160 or digest(raw[3*RATE:4*RATE, 0].astype("<i2")) != cal["sha256"]
                or not all(activity(folder, t).all() for t in range(4, 8))):
            raise ValueError("fixture")
        quiet = windows[k, 4][2]
        lead = noise.copy()
        lead[:RATE] += windows[k, 4][4][:, None]
        for present, background in enumerate((noise, lead)):
            arms = (programs[:2], programs[2:])
            refs = [render(exes, quiet, cal, background)[0] for exes in arms]
            for kind, voice in zip(("original", "mid"), windows[k, 5][3:]):
                for scale in (1, .5):
                    v = scale*voice
                    for mode, other in variants(v):
                        speech = np.column_stack((v, other))
                        for hop in (150, 157, 166, 180):
                            start = hop*160
                            pair = background.copy()
                            pair[start:start+RATE] += speech
                            scores = []
                            for j, exes in enumerate(arms):
                                frames, key = render(exes, quiet, cal, pair)
                                # The analysis window includes the following hop.
                                if frames[:hop-1].tobytes() != refs[j][:hop-1].tobytes():
                                    raise ValueError("prefix drift")
                                if hop == 150:
                                    ref = original[j][k, kind, scale, mode]["arms"][present]
                                    short = pair[:3*RATE]
                                    prev, identity = render(exes, quiet, cal, short)
                                    if (identity != ref["sha256"] or
                                            identity != hashlib.sha256(packed(short)).hexdigest() or
                                            prev[:299].tobytes() != frames[:299].tobytes()):
                                        raise ValueError("original input or aligned output drift")
                                    for metric, value in measure(prev, short, noise, start, v).items():
                                        if not np.allclose(value, ref[metric], rtol=0, atol=1e-9):
                                            raise ValueError("original score drift")
                                scores.append(measure(frames, pair, noise, start, v))
                            rows.append(dict(case=k, lead=present, kind=kind, scale=scale,
                                             mode=mode, hop=hop, sha256=key, scores=scores))
    if len(rows) != 512 or len({r["sha256"] for r in rows}) != 512:
        raise ValueError("coverage")
    summary = []
    for hop in (150, 157, 166, 180):
        for present in (0, 1):
            subset = [r for r in rows if r["hop"] == hop and r["lead"] == present]
            def passed(s):
                return [s["delta"] >= -.3, *(v >= 3 for v in s["gap"]+s["end"])]
            a = np.array([[passed(s) for s in r["scores"]] for r in subset])
            if a.shape != (64, 2, 5):
                raise ValueError("stratum")
            summary.append(dict(hop=hop, lead=present, counts=a.sum(0).tolist(),
                                gains=(a[:, 1] & ~a[:, 0]).sum(0).tolist(),
                                losses=(a[:, 0] & ~a[:, 1]).sum(0).tolist()))
    return dict(met=not any(sum(r["losses"]) for r in summary) and
                any(sum(r["gains"]) for r in summary), summary=summary, rows=rows)


if __name__ == "__main__":
    print(json.dumps(assess([Path(p) for p in sys.argv[1:]]), allow_nan=False))
