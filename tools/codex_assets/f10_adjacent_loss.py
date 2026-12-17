"""FE-F10-176. Attribute adjacent-window losses to aligned output frames."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_motion_timing import RATE, digest, evidence, setups, variants
from union_retest import drop, score


def play(programs, pair, quiet, cal, expected, hashes):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    data = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    data += b"".join(bytes([1])+hop.tobytes() for hop in hops)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("input drift")
    streams = []
    for arm, sha in zip(programs, hashes):
        raw = []
        for exe in arm:
            result = subprocess.run([exe], input=data, check=True, capture_output=True, timeout=30)
            if result.stderr:
                raise ValueError("stderr")
            raw.append(result.stdout)
        if raw[0] != raw[1] or hashlib.sha256(raw[0]).hexdigest() != sha:
            raise ValueError("output drift")
        streams.append(np.frombuffer(raw[0], "=f4").reshape(201, 161))
    if not np.array_equal(streams[0][:, 160], streams[1][:, 160]):
        raise ValueError("decision drift")
    return np.array([s[101:, :160] for s in streams], dtype=float), streams[0][:, 160]


def detail(audio, mask, pure_energy, voice, base):
    change = audio[1]-audio[0]
    energy = np.sum(change**2, axis=1)
    frames = []
    for i in np.flatnonzero(energy):
        restored = audio[1].copy()
        restored[i] = audio[0, i]
        j = 100+i
        frames.append(dict(offset=int(i), energy=energy[i], background=pure_energy[i],
                           mask=mask[j:j+2].astype(int).tolist(),
                           prior=int(np.count_nonzero(mask[j-10:j])),
                           projection=change[i]@voice.reshape(100, 160)[i],
                           restored=score(restored.ravel(), voice)-base))
    return dict(frames=frames, fraction=float(energy[pure_energy == 0].sum()/energy.sum())
                if frames else None)


def evaluate(parent, candidate, dry_run):
    locks = [evidence("163.results", "3359d009a3ab3c9902b2237f324e9ee50ffae2414fb765916197edd404629ed2"),
             evidence("174.results", "b9f6de1e758872166204a367d9f43de97085df9de3e529ebb08f4d39592c4c10")]
    programs = [[p, Path(str(p)+"san")] for p in (parent, candidate)]
    for arm, lock in zip(programs, locks):
        if [hashlib.sha256(p.read_bytes()).hexdigest() for p in arm] != [
                s.split()[0] for s in lock["binary_sha256"].splitlines()]:
            raise ValueError("binary identity")
    inputs = evidence("97.results", "5e203f56600467d4363807b7354171eb5b94e6a028d6c32e3d854103b81e541f")["records"]
    old = evidence("126.results", "e7ef76c4eb4a7ac28607d1d98ba0a0850fa437c2acdd989b7ec395df7ec940ea")["development"]
    arms = [evidence("164.results", "e6f9afeae142af175a48921489975d28c282358067192122983f485ae2dbfe45")["development"],
            evidence("175.results", "1a7442cf5a4de6a907fbaf43d42a392ba466153a9fd23abe16e02e50e21ff14a")["development"]]
    if dry_run:
        return dict(views=32)
    quiet, cal, _, noise, _, voices = setups([])[13, 0]
    background = noise[:2*RATE]

    def render(i, pair):
        return play(programs, pair, quiet, cal, inputs[i]["sha256"], [a["outputs"][i] for a in arms])

    pure, _ = render(131, background)
    pure_energy = np.sum((pure[1]-pure[0])**2, axis=1)
    attenuation = [drop(background[RATE:], y.ravel()) for y in pure]
    if attenuation != [a["scores"]["adjacent_drop"][3] for a in arms]:
        raise ValueError("pure score drift")
    rows, losses = {}, []
    for kind, voice in zip(("original", "mid"), voices):
        for scale in (1, .5):
            v = scale*voice
            for mode, other in variants(v):
                i = 96+len(rows)
                pair = background.copy()
                pair[RATE:] += np.column_stack((v, other))
                if digest(pair[RATE:].astype("<f8")) != old["adjacent"]["rows"][i]["sha256"]:
                    raise ValueError("fixture drift")
                audio, mask = render(i+68, pair)
                base = score(pair[RATE:, 0], v)
                delta = [score(y.ravel(), v)-base for y in audio]
                if delta != [a["scores"]["adjacent_voice"][i] for a in arms]:
                    raise ValueError("mixed score drift")
                rows[i] = dict(kind=kind, scale=scale, mode=mode, delta=delta,
                               **detail(audio, mask, pure_energy, v, base))
                if delta[0] >= -.3 > delta[1]:
                    losses.append(i)
    if len(rows) != 32 or losses != [122, 125, 127]:
        raise ValueError("coverage")
    return dict(met=all(rows[i]["fraction"] > .5 for i in losses), rows=rows,
                losses=losses, attenuation=attenuation, pure_energy=pure_energy.tolist())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
