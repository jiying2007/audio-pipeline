"""FSDD official training split. Diagnose which request starts a release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import subprocess
import wave
from zipfile import ZipFile

import numpy as np

from f10_digit_offset_validation import measure
from f10_release_waves import evidence, model, passed, setups, waveform
from f10_short_offset import delayed
from f10_trigger_interval import interval



def clips(path, reserved=False):
    raw = (Path(__file__).resolve().parents[2]/"docs/research/frontend-evolution-v1/FE_F10_434_INPUTS.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "a2b391ef26c0760271b82bbcce836c4ca47da4b87c612aab145306e0820bb7d3":
        raise ValueError("manifest")
    meta = json.loads(raw)
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["archive_sha256"]:
        raise ValueError("archive")
    for batch in (285, 433):
        prior = json.loads((Path(__file__).resolve().parents[2] /
                            f"docs/research/frontend-evolution-v1/FE_F10_{batch}_INPUTS.json").read_bytes())
        if {r["sha"] for r in prior["files"]} & {r["sha"] for r in meta["files"]}:
            raise ValueError("role overlap")
    speakers = meta["speakers"][4:] if reserved else meta["speakers"][:4]
    seen = set()
    samples = []
    with ZipFile(path) as z:
        if z.comment.decode() != meta["commit"]:
            raise ValueError("revision")
        for r in meta["files"]:
            if r["path"].split("_")[1] not in speakers:
                continue
            blob = z.read("free-spoken-digit-dataset-"+meta["commit"]+"/"+r["path"])
            git = hashlib.sha1(f"blob {len(blob)}\0".encode()+blob).hexdigest()
            digest = hashlib.sha256(blob).hexdigest()
            if digest in seen or git != r["sha"] or len(blob) != r["size"]:
                raise ValueError("blob identity")
            seen.add(digest)
            with wave.open(BytesIO(blob)) as w:
                if w.getparams()[:3] != (1, 2, 8000) or w.getcomptype() != "NONE":
                    raise ValueError("PCM")
                count = w.getnframes()
                v = np.frombuffer(w.readframes(count), "<i2").astype(float)
                if not count or count != len(v) or not np.any(v):
                    raise ValueError("samples")
            x = np.interp(np.arange(count*2)*.5, np.arange(count), v)
            samples.append((digest, x/np.max(np.abs(x))))
    if len(samples) != len(speakers)*10:
        raise ValueError("coverage")
    return samples


def actions(mask, a, b, extra, long, short):
    j = np.arange(len(mask))
    primary = a | extra
    last = np.maximum.accumulate(np.where(mask & extra, j, -1))
    reset = np.maximum.accumulate(np.where(~mask, j, -1))
    base = (interval(mask, primary & b, b, 18) | (primary & mask)
            | ((last > reset) & (j-last < 20)))
    return base | (mask & (long | short))


def status(raw, active, speech, early, metrics):
    stats = [bool(raw[speech].any()), bool(active[speech].any()),
             bool(raw[early].any()), bool(active[early].any()), all(passed(metrics))]
    return stats+[not any(stats[:2]) and all(stats[2:])]


def evaluate(candidate, parent, slow, fast, probe, coherence, support, archive, dry_run,
             reserved=False, intervention=None):
    evidence("432.results", candidate)
    evidence("430.results", parent)
    specs = [evidence(n+".results", pin)["development"]["selected"] for n, pin in
             (("427", "987f0a9515b582aa1f09a28f65b2edb09febda21d0d0c86627ae21d3719d3faf"), ("431", "363edba9721166f4786305d39a4c6a75b7406b22ed4dded13b58f940e67d8551"))]
    timers = [[p, Path(str(p)+"san")] for p in (slow, fast, probe)]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for group in timers for p in group] != ["bc5b3eb0c06b94ab51a4b8b8dd92fac4149f1572fcca054bea65515851185c1c","4663fb3fbc86aaf5619e6875f07770ff3758571fc410b1780422c33ef06cf44a","6294d69f931152db52c816e3456f324471896ab62ae631051ed391bff3f73203","67bfab50f06e92dc87614142723db2478dec5b53e2ab562c68c56cb922fc8401","db73abeb7a4c56925bcc0d6aa4890aa615233ffc144e79b4e5179ec57ba1d201","62fec6a006deee972e885a728297ebc312b4020797bbe87d5028bdbef0e96381"]:
        raise ValueError("identity")
    models = {k: [model(coherence, "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d", k),
                  model(support, "da3eb04786af162da763d75161b5ff3da9635ce8778e48c4824bb4535416cf8d", 359, "77bdf8a39aa42ddb2aedbb4e532069a73c4ee518c3355242abf67a2015c2ae0a", k)]
              for k in (5, 13)}
    audio = clips(archive, reserved)
    if dry_run:
        return dict(files=len(audio), views=len(audio)*4)
    setup = setups([])
    start = 140*160+37

    def test(job):
        i, k, scale = job
        quiet, cal, bg, noise = setup[k, 0][:4]
        digest, original = audio[i]
        v = original*scale
        end = start+len(v)
        pair = bg.copy()
        if end+8160 > len(pair):
            raise ValueError("length")
        pair[start:end] += v[:, None]
        j = np.arange(330)
        speech = ((j+2)*160 > start) & (j*160 < end)
        first = (end+159)//160
        early = slice(first, first+20)
        programs = timers[2]
        mask = waveform(programs, quiet, cal, pair, np.zeros(330, bool))[:, 160] > 0
        flags, shadow = [], []
        for m, w, cut in models[k]:
            x = m.features(pair)
            if not flags:
                features = x
            flags.append(x@w > cut)
            reduced = w.copy()
            reduced[8:12] = 0.
            shadow.append(x@reduced > cut)
        a, b = flags
        both = shadow[0] & shadow[1]
        extra = both & ~np.r_[False, both[:-1]] & ~a & ~b
        long, short = [delayed(features, spec) for spec in specs]
        requests = (a, b, extra, long, short)
        raw = np.logical_or.reduce(requests)
        active = actions(mask, *requests)
        y = waveform(programs, quiet, cal, pair, active)
        if not np.array_equal(y[:, 160] > 0, mask):
            raise ValueError("mask drift")
        metrics = measure(y, pair, noise, start, v)
        onset = np.flatnonzero(speech)[0]
        # Counterfactual split for reporting only. Neither mask controls the waveform.
        carry = actions(mask, *(r & (j < onset) for r in requests)) & speech
        during = actions(mask, *(r & (j >= onset) for r in requests)) & speech
        if not np.array_equal(carry | during, active & speech):
            raise ValueError("decomposition")
        result = dict(index=i, sha256=digest, k=k, peak=scale, samples=len(v), metrics=metrics,
                      stats=status(raw, active, speech, early, metrics),
                      origins=[int((r & speech).sum()) for r in requests],
                      carry=int(carry.sum()), during=int(during.sum()), both=int((carry & during).sum()),
                      active=int(active[speech].sum()), direct=int((raw & mask & speech).sum()))
        if intervention is not None:
            result["paired"] = intervention(pair, requests, mask, active, y, programs, quiet, cal,
                                             noise, start, v, speech, early)
        wire = b"\x00"+b"".join(b"\x01"+row.tobytes() for row in features.astype("=f8"))
        return result, wire, long.tobytes(), short.tobytes()

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows, wires, left, right = zip(*pool.map(test, product(range(len(audio)), (5, 13), (750, 3000))))
    for spec, group, expected in zip(specs, timers, (left, right)):
        header = np.r_[spec["weights"], spec["threshold"]].astype("=f8").tobytes()
        for exe in group:
            p = subprocess.run([exe], input=header+b"".join(wires), capture_output=True,
                               check=True, timeout=30)
            if p.stderr or p.stdout != b"".join(expected):
                raise ValueError("C mismatch")
    return dict(rows=rows, totals=np.array([r["stats"] for r in rows]).sum(axis=0).tolist())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("candidate")
    cli.add_argument("parent")
    for name in ("slow", "fast", "probe", "coherence", "support", "archive"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
