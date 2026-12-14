"""FE-F10-41. Identical visible packets, counterfactual hidden reference polarity."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from gap_swap_external import reference, sha256_file
from history import IDS, LENGTHS, RATE, cases, deviation, guarded


def geometry(a, b, zero):
    def distance(x, y):
        return float(np.sqrt(np.sum((x-y)**2)))
    da, db, separation = distance(a, zero), distance(b, zero), distance(a, b)
    tight, loose = 10**(-1/20), 10**(.3/20)
    result = dict(distance=separation, original_radius=da, inverted_radius=db)
    for label, u, v in (("both", tight, tight), ("original", tight, loose), ("inverted", loose, tight)):
        result[label+"_excluded"] = separation > u*da+v*db if min(da, db) > 0 else None
    return result


def test():
    x = np.array([1., 0.])
    if (not geometry(x, -x, 0.)["both_excluded"] or
            geometry(x, x, 0.)["both_excluded"] or
            geometry(x, x, x)["both_excluded"] is not None):
        raise ValueError("invalid distance bound")


def run(build):
    test()
    if sha256_file(build/"f10_energy") != "e80694f3cfb66bb61af440f9fa6bfcd7d001e04a14bba329db39ba384fcb5cae":
        raise ValueError("unknown ENERGY")
    old = reference("08", "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e")["stress"]
    energy = reference(15, "d6472de9c0a7d750a94a26d51ce68e21b435ebcca48e3fbd4feb84661621fe4a")["gap"]

    def indexed(obj):
        records = {(r["case"], r["channel"], r["frames"]): r for r in obj["rows"]}
        if len(records) != 80 or len(obj["rows"]) != 80:
            raise ValueError("bad coverage")
        return records

    original, controls = indexed(old), indexed(energy)
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for channel in (0, 1):
            pair = np.column_stack((mic[region, channel].reshape(400, 160),
                                    ref[region].reshape(400, 160))).astype(np.int16)
            raw = pair.tobytes()
            intact, _ = guarded(build, raw, "intact", 1, "energy")
            for n in LENGTHS:
                key = case["case"], channel, n
                if hashlib.sha256(raw).hexdigest() != original.pop(key)["input_sha256"]:
                    raise ValueError("development input changed")
                altered = pair.copy()
                hidden = altered[200:200+n, 160:]
                if np.any(hidden == -32768):
                    raise ValueError("negation overflow")
                hidden *= -1
                other = altered.tobytes()
                changed, _ = guarded(build, other, "intact", 1, "energy")
                outputs = []
                for mode in ("zero", "pause"):
                    a, stats = guarded(build, raw, mode, n, "energy")
                    b, stats2 = guarded(build, other, mode, n, "energy")
                    if a.tobytes() != b.tobytes() or stats.tobytes() != stats2.tobytes():
                        raise ValueError("masked reference leaked into visible state")
                    outputs.append(a)
                zero, candidate = outputs
                window = slice(200+n, 250+n)
                score = deviation(intact, zero, candidate, window)
                if score != controls.pop(key)["total"]:
                    raise ValueError("registered total mismatch")
                modified = deviation(changed, zero, candidate, window)
                rows.append(dict(case=case["case"], channel=channel, frames=n,
                                 inverted_sha256=hashlib.sha256(other).hexdigest(),
                                 original_db=score["delta_db"], inverted_db=modified["delta_db"],
                                 **geometry(intact[window], changed[window], zero[window])))
    if original or controls:
        raise ValueError("missing data")
    groups = []
    for ch in (0, 1):
        for n in LENGTHS:
            cases_here = [r for r in rows if r["channel"] == ch and r["frames"] == n]
            group = dict(channel=ch, frames=n)
            for field in ("original", "inverted"):
                values = [r[field+"_db"] for r in cases_here]
                group[field] = bool(None not in values and min(values) <= -1 and max(values) <= .3)
            groups.append(group)
    if [dict(channel=g["channel"], frames=g["frames"], met=g["original"]) for g in groups] != energy["groups"]:
        raise ValueError("registered group drift")
    return dict(rows=rows, groups=groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    print(json.dumps(run(parser.parse_args().build), allow_nan=False))
