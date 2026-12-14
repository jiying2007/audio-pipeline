"""FE-F10-391. Bounded scaling of the current reference for gate decisions."""
import argparse
import json
import numpy as np

from f10_window_grid import IDS, RATE, cases, digest, read


def bounds(predicted, observed):
    x = predicted @ predicted
    y = observed @ observed
    z = 2*(predicted @ observed)
    if z <= 0 or x <= 0 or y <= 0:
        return 0., 0., 0.
    def agreement(scale):
        return scale*z/(x+scale**2*y)
    peak = np.clip(np.sqrt(x/y), .99, 1.01)
    lo = min(agreement(.99), agreement(1.01))
    hi = agreement(peak)
    grid = agreement(np.linspace(.99, 1.01, 1001))
    if not (abs(grid.min()-lo) < 1e-12 and abs(grid.max()-hi) < 1e-9):
        raise ValueError("extrema")
    return tuple(float(np.float32(v)) for v in (lo, agreement(1.), hi))


def evaluate(period_pin, stress_pin, dry_run):
    periods = read(335, period_pin)["rows"]
    stress = read(347, stress_pin)["levels"]
    old = {tuple(r["key"]): r for r in read(330, "d44021ebec3d01230dd4db815bd4a58d3a8c096f9e90f5eb6a9fcf0201aeab26")["rows"]}
    signed = {(int(p), tuple(r["key"])): r for p, group in stress.items() for r in group["rows"]}
    if len(periods) != 48 or len(old) != 48 or len(signed) != 96:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=144)
    sources = {case["case"]: (int((case["window_sec"][0]-.5)*RATE), mic, ref)
               for case, _, mic, ref in cases(IDS)}
    rows = []
    for record in periods:
        k = tuple(record["key"])
        case, ch, n = k
        start, mic, ref = sources[case]
        w = slice(start, start+64000)
        original = np.column_stack((mic[w, ch].reshape(-1, 160), ref[w].reshape(-1, 160))).astype("=i2")
        for level in (100, 99, 101):
            data = original.copy()
            data[200+n, 160:] = np.rint(data[200+n, 160:]*(level/100))
            if level == 100:
                events = old[k]["before"]
            else:
                frozen = signed[level, k]
                if digest(data.tobytes()) != frozen["clean"]:
                    raise ValueError("input")
                events = frozen["events"]
                if level == 99 and events != old[k]["after"]:
                    raise ValueError("event")
            trials = []
            for idx, first in enumerate((200, 198)):
                _, frame, repeated, value, baseline = events[idx]
                lag = record["before"][idx][0]
                if repeated or lag != record["after"][idx][0]:
                    raise ValueError("period")
                if lag:
                    history = data[:first, 160:].astype(float).ravel()
                    predicted = history[-lag:][(np.arange(160)+160*(frame-first)) % lag]
                    lo, center, hi = bounds(predicted, data[frame, 160:].astype(float))
                else:
                    lo = center = hi = 0.
                active = bool(lo <= 152/256 and hi >= 151/256)
                if (center != value or bool(baseline) != (151/256 <= center <= 152/256)
                        or (baseline and not active)):
                    raise ValueError("gate reconstruction")
                trials.append(dict(lo=lo, center=center, hi=hi, active=active, prior=bool(baseline)))
            rows.append(dict(key=k, percent=level, single=trials[0], first_double=trials[1],
                             target=bool(signed[99, k]["single"]["original"] < 0)))
    lut = {(tuple(r["key"]), r["percent"]): r for r in rows}
    for (k, level), r in lut.items():
        other = lut[(k[0], 1-k[1], k[2]), level]
        if any(r[name] != other[name] for name in ("single", "first_double")):
            raise ValueError("channels")
    if len(lut) != 144 or sum(r["target"] for r in rows) != 12:
        raise ValueError("target coverage")
    return dict(rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("period_pin")
    cli.add_argument("stress_pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
