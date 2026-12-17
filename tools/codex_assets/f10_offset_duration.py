"""Paired timing-only stress for the frozen history detector."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_offset_history import design, extractor, pulse, rows
from f10_release_waves import evidence, setups, sources
from f10_timer_shift import variants


def evaluate(reference, selection, path, dry_run):
    frozen = evidence("428.results", reference)["development"]
    spec = evidence("427.results", selection)["development"]["selected"]
    feature = extractor(path)
    weights = np.array(spec["weights"])
    records = {(r["i"], r["off"]): r for r in rows(416, "e4d228f47260d916a6936f279cd7208dbd563940069781cf518beaa75d9a6c80")}
    def read(n, key):
        return evidence(f"{n}.results", key)["development"]["rows"]

    inputs = read(243, "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")
    original = read(127, "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")
    shifts = {(r["index"], r["offset"]): r["input"] for r in
              read(366, "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8") +
              read(369, "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de") +
              read(379, "69e1afd877f7c10626e608a2931228f3538178e4b78bd5760f59e071fc1060ac") if r["offset"]}

    if len(records) != 928 or len(original) != 512 or spec["lag"] != 80:
        raise ValueError("coverage")
    if dry_run:
        return dict(original=len(records), pressure=3*len(original))
    setup, load = setups([]), sources()
    pulses = hashlib.sha256()
    stats = {n: [Counter(), Counter()] for n in (100, 50, 80, 95)}
    errors = []

    def score(pair):
        x = feature.features(pair)
        return pulse(design(x, 80) @ weights, spec["threshold"])

    def tally(i, offset, start, lead, length, base, hit):
        end = start+length*160
        first = (end+159)//160
        j = np.arange(len(hit))
        speech = (((j+2)*160 > start) & (j*160 < end)) | ((j < 100) & bool(lead))
        for delay, flags in enumerate((hit, np.r_[False, hit[:-1]])):
            timely = bool(flags[first:first+20].any())
            bad = np.flatnonzero(flags & speech)
            stats[length][delay].update(n=1, timely=int(timely), errors=len(bad),
                                        views=int(len(bad) > 0))
            if base is not None:
                stats[length][delay]["gained"] += int(timely and not base)
            if len(bad):
                errors.append([i, offset, length, delay, (bad-first).tolist()])

    for key in records:
        i, offset = key
        k = records[key]["k"]
        r = original[i-136] if i >= 136 else None
        lead = r["lead"] if r else 1
        quiet, cal, bg, noise, _, voices = setup[k, lead]
        voice = r["scale"]*voices[("original", "mid").index(r["kind"])] if r else .5*voices[1]
        start = inputs[i]["start"]+offset
        if offset:
            pair = bg.copy()
            pair[start:start+16000] += np.column_stack((voice, dict(variants(voice))[r["mode"]]))

            hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
            digest = hashlib.sha256(b"".join(bytes([1])+h.tobytes() for h in hops)).hexdigest()
            if digest != shifts[key]:
                raise ValueError("shift")
        else:
            pair, digest = load(i)
            if digest != inputs[i]["sha256"]:
                raise ValueError("original")

        flags = score(pair)
        pulses.update(flags.tobytes())
        tally(i, offset, start, lead, 100, records[key]["new"][2], flags)

    if pulses.hexdigest() != frozen["digest"] or stats[100][0]["errors"] != sum(
            group["speech"] for group in frozen["groups"]):
        raise ValueError("pulse drift")
    for i, r in enumerate(original, 136):
        pair, identity = load(i)
        start = inputs[i]["start"]
        bg = setup[r["case"], r["lead"]][2]
        if identity != inputs[i]["sha256"]:
            raise ValueError("pressure source")
        full = score(pair)
        for length in (50, 80, 95):
            end = start+length*160
            cut = pair.copy()
            cut[end:] = bg[end:]
            cropped = score(cut)
            prefix = end//160-1
            if not np.array_equal(cropped[:prefix], full[:prefix]):
                raise ValueError("noncausal")
            tally(i, 0, start, r["lead"], length, None, cropped)
    return dict(groups=stats, errors=errors, digest=pulses.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("selection")
    parser.add_argument("path", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
