"""FE-F10-301. Exhaustive scalar-prefix threshold feasibility on development data."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from f10_history_snapshot import IDS, RATE, REFERENCE, cases, run
from f10_interval_bound import aligned, recovery
from f10_snapshot_gate_bound import ARMS, index, read


def energy(values):
    # All finite binary32 samples are integral in units of 2**-149.
    return sum(int(float(x) * 2**149)**2 for x in values.flat)


def ratios(probe, dry_run):
    san = Path(str(probe) + "san")
    if [sha256(p.read_bytes()).hexdigest() for p in (probe, san)] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "60111cf082c9a48a1a83bd99c08b47fd8fbf7c27779b23464599a4d16a145f89"]:
        raise ValueError("binary drift")
    source = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if sha256(source).hexdigest() != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("input drift")
    pins = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
            for r in json.loads(source)["stress"]["rows"]}
    result = {}
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0] - .5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            data = np.column_stack((mic[region, ch].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype("=i2")
            raw = data.tobytes()
            key = (case["case"], ch)
            if any(pins[key + (n,)] != sha256(raw).hexdigest() for n in (1, 2, 3)):
                raise ValueError("original drift")
            if dry_run:
                continue
            y = run(probe, raw, 3)
            if key == (IDS[0], 0) and run(san, raw, 3).tobytes() != y.tobytes():
                raise ValueError("sanitizer")
            for arm, end, i in (("single", 200, 2), ("double", 198, 4)):
                window = slice(end-32, end-16)
                x = data[window, :160].astype(float)/32768
                if not np.array_equal(y[i, window], y[0, window]):
                    raise ValueError("prefix drift")
                result[key + (arm,)] = Fraction(energy(y[i, window]), energy(x))
    return result


def main(probe, digest, dry_run):
    base, corrected, gated = [recovery(read(n, h)) for n, h in (
        (136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"),
        (293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34"),
        (297, "e29611574284bd6e6ee81ec3e66fcf9c35fd63d08610b41e1d7831d5b117774a"))]
    keys = set(base)
    if set(corrected) != keys or set(gated) != keys:
        raise ValueError("key drift")
    prior, actual = [[index(data[t]["rows"], keys) for t in ("pre", "early", "weak")]
                     for data in (read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d"), read(299, digest))]
    aligned(prior, actual)
    ratios_by_key = ratios(probe, dry_run)
    if dry_run:
        return dict(views=len(keys))
    if len(ratios_by_key) != 32:
        raise ValueError("coverage")

    def evaluate(selected, check=False):
        net, failures, groups = [0, 0], 0, {}
        for k in keys:
            for i, arm in enumerate(ARMS):
                use = k[:2] + (arm,) in selected
                row = (corrected if use else base)[k][arm]
                if check and row != gated[k][arm]:
                    raise ValueError("recovery replay")
                value = row["total"]["delta_db"]
                ref = base[k][arm]["total"]["delta_db"]
                net[i] += (value < ref) - (value > ref)
                groups.setdefault((arm, *k[1:]), []).append(value)
                for old, new in zip(prior, actual):
                    score = old[k]["candidate" if use else "baseline"][arm]
                    if check and score != new[k]["candidate"][arm]:
                        raise ValueError("weak replay")
                    failures += int(score["error"] > old[k]["baseline"][arm]["error"]
                                    or (use and old[k]["rounding"][arm]["beyond"] > 0))
        passed = len(groups) == 12 and all(len(g) == 8 and min(g) <= -1 and max(g) <= .3
                                           for g in groups.values())
        return dict(net=net, failures=failures, recovery=passed and min(net) > 0)

    fixed = evaluate({k for k, r in ratios_by_key.items() if r < Fraction(1, 2)}, True)
    outcomes = [evaluate(set())]
    for cutoff in sorted(set(ratios_by_key.values())):
        outcomes.append(evaluate({k for k, r in ratios_by_key.items() if r <= cutoff}))
    recovered = [v["failures"] for v in outcomes if v["recovery"]]
    return dict(fixed=fixed, cuts=len(outcomes), recovering=len(recovered),
                minimum_failures=min(recovered, default=None),
                protected=sum(v["failures"] == 0 for v in outcomes), met=0 in recovered)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("digest")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(parser.parse_args())), allow_nan=False))
