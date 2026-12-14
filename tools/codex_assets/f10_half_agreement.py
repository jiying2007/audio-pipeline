"""FE-F10-394. Causal half-frame coherence of previously rejected returns."""
import argparse
import json
import numpy as np

from f10_gap_agreement_range import IDS, RATE, bounds, cases, digest, read


def halves(p, r):
    def cosine(a, b):
        energy = (a@a)*(b@b)
        return float((a@b)/np.sqrt(energy)) if energy > 0 else None
    return [cosine(p[i:i+80], r[i:i+80]) for i in (0, 80)]


def observations(gate_pin, conflict_pin, dry_run):
    periods = {tuple(r["key"]): r["before"] for r in read(
        335, "b5055577b739e5593c193376e74f85f1ac4ea1ff9d9df4387bdaf8b3c2ef5678")["rows"]}
    anchors = read(391, gate_pin)["rows"]
    changes = read(393, conflict_pin)["rows"]
    stress = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    hashes = {(int(p), tuple(r["key"])): r["clean"] for p, v in stress.items() for r in v["rows"]}
    if len(anchors) != 144 or len(changes) != 6 or len(periods) != 48:
        raise ValueError("coverage")
    if dry_run:
        return
    sources = {case["case"]: (int((case["window_sec"][0]-.5)*RATE), mic, ref)
               for case, _, mic, ref in cases(IDS)}
    for row in anchors:
        k, level = tuple(row["key"]), row["percent"]
        case, ch, n = k
        start, mic, ref = sources[case]
        w = slice(start, start+64000)
        data = np.column_stack((mic[w, ch].reshape(-1, 160), ref[w].reshape(-1, 160))).astype("=i2")
        data[200+n, 160:] = np.rint(data[200+n, 160:]*(level/100))
        if level != 100 and digest(data.tobytes()) != hashes[level, k]:
            raise ValueError("identity")
        for j, (name, first, frame) in enumerate((("single", 200, 200+n), ("first_double", 198, 199))):
            lag = periods[k][j][0]
            predicted = np.zeros(160)
            if lag:
                history = data[:first, 160:].astype(float).ravel()
                predicted = history[-lag:][(np.arange(160)+160*(frame-first)) % lag]
            observed = data[frame, 160:].astype(float)
            gate = row[name]
            if bounds(predicted, observed) != (gate["lo"], gate["center"], gate["hi"]):
                raise ValueError("gate")
            yield k, level, name, gate, bool(name == "single" and row["target"]), predicted, observed


def evaluate(gate_pin, conflict_pin, dry_run):
    records = list(observations(gate_pin, conflict_pin, dry_run))
    if dry_run:
        return dict(views=144)
    if halves(np.zeros(160), np.ones(160)) != [None, None]:
        raise ValueError("silence")
    seen, rows = {}, []
    for k, level, name, gate, target, p, r in records:
        values = halves(p, r)
        if values != halves(p, r*2):
            raise ValueError("amplitude")
        key = (k[0], k[2], level, name)
        if seen.setdefault(key, values) != values:
            raise ValueError("reference")
        if gate["active"] and not gate["prior"]:
            gap = abs(values[0]-values[1]) if None not in values else 3.
            rows.append(dict(key=k, percent=level, branch=name, target=target, cosine=values, gap=gap))
    if len(records) != 288 or len(seen) != 144 or len(rows) != 6 or sum(r["target"] for r in rows) != 4:
        raise ValueError("coverage")
    need = max(r["gap"] for r in rows if r["target"])
    reject = min(r["gap"] for r in rows if not r["target"])
    return dict(rows=rows, need=need, reject=reject, feasible=need <= .25 and need < reject)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("gate_pin")
    cli.add_argument("conflict_pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
