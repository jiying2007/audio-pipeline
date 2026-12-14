"""FE-F10-254. Necessary history to separate protected speech and release."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_gain_bound import basis, evidence, mid, render, setups, sources


def history(bits, j, length):
    return bits[max(0, j+1-length):j+1].rjust(length, b"\xff")


def assess(z, ref, steps):
    y = z+steps.sum(axis=0)
    norm = np.linalg.norm(y)
    # Project all independent [0, 1] combinations onto the full-release output.
    lower = np.vdot(y, z).real + np.minimum((steps @ y.conj()).real, 0).sum()
    return float(lower/(norm*ref*10**(-3/20))), float(20*np.log10(ref/norm))


def evaluate(base, new, dry_run):
    if history(b"abc", 1, 3) != b"\xffab" or history(b"ab", 1, 1) != b"b":
        raise ValueError("prefix")
    arms = [[p, Path(str(p)+"san")] for p in (base, new)]
    pins = ["62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252",
            "c3a035277a68f921a94a9cefbe86ecc066c8b5b968f69f865fb7bf1b950f7286", "d93c03313b175fae4f403678bd67037dcc823939c5c9562c7930f376c7ff906e"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != pins:
        raise ValueError("probe identity")
    prior = evidence("253.results", "d74de6ba855974f105deb5bb17cfc2451df40f347038fdc8ab1def69bccceef5")["development"]["rows"]
    oracle = evidence("251.results", "000230d8c2101cbf6c2b82efdf73d72d2be87a32df440a4359db943f52ad178a")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    if len(prior) != 21 or len(oracle) != 21:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(prior))
    load = sources()
    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    speech, trials = [], []
    for r, expected in zip(prior, oracle):
        i = r["index"]
        pair, key = load(i)
        outputs = [render(arm, quiet, cal, pair) for arm in arms]
        a, b = [y for y, _ in outputs]
        if (i != expected["index"] or key != r["sha256"] or any(d != key for _, d in outputs)
                or np.flatnonzero(a[:, 160] != b[:, 160]).tolist() != r["released"]):
            raise ValueError("input or release drift")
        bits = (3*a[:, 160]+b[:, 160]).astype("u1").tobytes()
        start = inputs[i]["start"]
        first = start+16000
        for j in np.flatnonzero(a[:, 160]).tolist():
            if j*160 < 16000 or ((j+2)*160 > start and j*160 < first):
                speech.append((bits, j, i))
        w = slice(first, first+8000)
        z = mid(a[:, :160].ravel()[w].astype(float))
        ref = np.linalg.norm(mid(noise[w, 0]))
        offset = (first+159)//160
        js = np.arange(offset, offset+50)
        js = js[a[js, 160] != 0]
        steps = -.5*mid(basis(pair, first, js))
        if abs(assess(z, ref, steps)[1]-expected["full_db"][0]) > 1e-9:
            raise ValueError("oracle drift")
        trials.append((i, bits, offset, js.tolist(), z, ref, steps))

    matches = {}
    for length in range(1, 102):
        seen = {}
        for bits, j, i in speech:
            seen.setdefault(history(bits, j, length), (i, j))
        for i, bits, _, js, *_ in trials:
            for j in js:
                hit = seen.get(history(bits, j, length))
                if hit is not None:
                    if length > 1 and matches[i, j][0] != length-1:
                        raise ValueError("non-nested history")
                    matches[i, j] = (length, *hit)
    rows = []
    for i, _, offset, js, z, ref, steps in trials:
        longest = [matches.get((i, j), (0, None, None)) for j in js]
        conflict = np.array([t[0] for t in longest])
        points = []
        for length in sorted({1, 20, 101} | {int(n)+1 for n in conflict if n < 101}):
            keep = conflict < length
            low, full = assess(z, ref, steps[keep])
            early = bool(np.any(np.array(js)[keep] < offset+20))
            points.append(dict(length=length, early=early, allowed=int(keep.sum()),
                               lower_ratio=low, full_db=full))
        rows.append(dict(index=i, frames=[[j, *v] for j, v in zip(js, longest)], points=points))
    def excluded(row, length):
        v = next(p for p in row["points"] if p["length"] == length)
        return not v["early"] or v["lower_ratio"] > 1
    counts = {str(n): sum(excluded(r, n) for r in rows) for n in (1, 20, 101)}
    return dict(met=counts["20"] > 0, excluded=counts, speech=len(speech), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "new"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
