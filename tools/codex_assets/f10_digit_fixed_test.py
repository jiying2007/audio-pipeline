"""Fixed FSDD test index 2. Never use this cohort to select models."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import wave
from zipfile import ZipFile

import numpy as np

from f10_digit_spatial_gain import (binaries, evidence, extractor, measure, setups,
                                    status, stream, summary, waveform)


def clips(path):
    raw = (Path(__file__).resolve().parents[2]/"docs/research/frontend-evolution-v1/FE_F10_453_INPUTS.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "0a8889d8c555eb260c6575b0563b746b613ab9af902cb630ba42031925b15ebb":
        raise ValueError("manifest")
    meta = json.loads(raw)
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["archive_sha256"]:
        raise ValueError("archive")
    for batch in (285, 433, 434):
        prior = json.loads((Path(__file__).resolve().parents[2] /
                            f"docs/research/frontend-evolution-v1/FE_F10_{batch}_INPUTS.json").read_bytes())
        if {r["sha"] for r in prior["files"]} & {r["sha"] for r in meta["files"]}:
            raise ValueError("role overlap")
    speakers = meta["speakers"]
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
            samples.append((digest, x/np.max(np.abs(x)), speakers.index(r["path"].split("_")[1])))
    if len(samples) != len(speakers)*10:
        raise ValueError("coverage")
    return samples


def evaluate(reference, parent, probe, coherence, archive, timer, candidate, dry_run):
    model = evidence("452.results", reference)["development"]["model"]
    evidence("449.results", parent)
    streams = binaries(timer, ["ca560bf6160a267a85804a61630173be91eb2820b93a4d9e226760e958b148b7","a54531ba6c1863fb726f9f332f2cc7e5da4d31490a54eaf7e6a290671b8bb138"])
    arms = [binaries(probe, ["db73abeb7a4c56925bcc0d6aa4890aa615233ffc144e79b4e5179ec57ba1d201","62fec6a006deee972e885a728297ebc312b4020797bbe87d5028bdbef0e96381"]), binaries(candidate, ["1db8448de23a2073e488432d3f016c1bdfa2b4bb683bcbf8e469d527308d3156","a3e6107a000d5db151b44d85fae19d497f5dd4ce48b786888d6d47fbe96d5676"])]
    feature = extractor(coherence)
    audio = clips(archive)
    if dry_run:
        return dict(files=len(audio), views=len(audio)*4)
    setup = setups([])
    start = 140*160+37

    def test(job):
        i, k, peak = job
        digest, v, speaker = audio[i]
        quiet, cal, bg, noise = setup[k, 0][:4]
        voice = v*peak
        pair = bg.copy()
        end = start+len(v)
        if end+8160 > len(pair):
            raise ValueError("length")
        pair[start:end] += voice[:, None]
        j = np.arange(330)
        speech = ((j+2)*160 > start) & (j*160 < end)
        first = (end+159)//160
        early = slice(first, first+20)
        mask = waveform(arms[0], quiet, cal, pair, np.zeros(330, bool))[:, 160] > 0
        x = feature.features(pair)
        if not np.array_equal(x[:179], feature.features(pair[:180*160])[:179]):
            raise ValueError("prefix")
        raw, action = stream(streams, x, mask, model)
        values = []
        for programs in arms:
            out = waveform(programs, quiet, cal, pair, action)
            if not np.array_equal(out[:, 160] > 0, mask):
                raise ValueError("mask")
            metrics = measure(out, pair, noise, start, voice)
            values.append(dict(stats=status(raw, action, speech, early, metrics), metrics=metrics,
                               active=int(action[speech].sum())))
        return dict(index=i, k=k, peak=peak, speaker=speaker, sha256=digest,
                    samples=len(voice), **values[0], paired=values[1])

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(test, product(range(60), (5, 13), (750, 3000))))
    return dict(rows=rows, overall=summary(rows), weak=summary([r for r in rows if r["peak"] == 750]),
                other=summary([r for r in rows if r["speaker"] >= 4]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("probe", "coherence", "archive", "timer", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
