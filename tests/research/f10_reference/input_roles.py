"""FE-F10-36. Inspect pinned source geometry and coverage without exporting signals."""
import argparse
import json
from pathlib import Path
import wave

import numpy as np

from gap_external import ROOT, inspect_wav, load_lock
from injection import sources
from meeting_transfer import clips
from motor import activity, cases


def run(ami, p808, aec):
    speech = [info["sha256"] for info, x in clips(ami) if x is not None]
    if len(speech) != 12 or len(set(speech)) != 12:
        raise ValueError("missing or duplicate clip")
    math = []
    for name, _ in sources(p808):
        with wave.open(str(p808/(name+".wav")), "rb") as f:
            data = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2)
            math.append(dict(source=name, frames=len(data),
                             identical_channels=np.array_equal(data[:, 0], data[:, 1])))
    pairs = []
    for case in load_lock(ROOT/"validation/hosted_aec.datasets.lock.json")["cases"]:
        shape = [inspect_wav(aec/"cases"/case["id"]/(k+".wav"), case[k])
                 for k in ("mic", "render")]
        pairs.append(dict(scenario=case["scenario"], moving=case["movement"], geometry=shape))
    motion = []
    for case, folder, mic, ref in cases(range(1, 17)):
        if mic.shape != (len(ref), 2):
            raise ValueError("length mismatch")
        item = dict(case=case["case"], samples=len(ref), reference_nonzero=bool(ref.any()),
                    identical_channels=np.array_equal(mic[:, 0], mic[:, 1]))
        if case["case"] in (5, 13):
            item["active_hops"] = [int(activity(folder, s).sum()) for s in (4, 5)]
        motion.append(item)
    return dict(ami_sha256=speech, p808=math, aec=pairs, local=motion)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs=3, type=Path, help="AMI P808 AEC")
    print(json.dumps(run(*parser.parse_args().folders), allow_nan=False))
