"""FE-F10-251. Offline release bounds, never used as a runtime schedule."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

from f10_gain_bound import basis, evidence, mid, projection, render, setups, sources


def suffix_bounds(z, steps):
    # Each step already includes the most negative allowed correction.
    # For suffix j use the full-release spectrum as the supporting direction.
    all_open = z+np.cumsum(steps[::-1], axis=0)[::-1]
    norms = np.linalg.norm(all_open, axis=1)
    cross = (all_open.conj() @ steps.T).real
    minimum = (all_open.conj() @ z).real + np.triu(np.minimum(cross, 0)).sum(axis=1)
    lower = np.divide(np.maximum(minimum, 0), norms, out=np.zeros_like(norms), where=norms > 0)
    return lower, norms


def check():
    rng = np.random.default_rng(251)
    z = rng.normal(size=8)+1j*rng.normal(size=8)
    steps = rng.normal(size=(5, 8))+1j*rng.normal(size=(5, 8))
    low, full = suffix_bounds(z, steps)
    for j in range(5):
        values = [np.linalg.norm(z+np.array(bits)@steps[j:])
                  for bits in itertools.product((0, 1), repeat=5-j)]
        if min(values) < low[j]-1e-10 or not np.isclose(full[j], values[-1]):
            raise ValueError("suffix bound")


def evaluate(base, dry_run):
    check()
    arm = [base, Path(str(base)+"san")]
    pins = ["62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in arm] != pins:
        raise ValueError("identity")
    prior = evidence("250.results", "98c4e240a2450d0a7e9e50e37a736ea3c8fb7446b9ab98954c7d10ec32f56a95")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    if len(prior) != 21:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(prior))
    load = sources()
    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    rows = []
    for r in prior:
        i = r["index"]
        pair, key = load(i)
        output, digest = render(arm, quiet, cal, pair)
        first = inputs[i]["start"]+16000
        w = slice(first, first+8000)
        js = np.arange(first//160-1, (first+8000+159)//160)
        locked = output[js, 160] != 0
        if key != digest or js[~locked].tolist() != r["hops"]:
            raise ValueError("schedule")
        z = mid(output[:, :160].ravel()[w].astype(float))
        ref = np.linalg.norm(mid(noise[w, 0]))
        limit = ref*10**(-3/20)
        columns = mid(basis(pair, first, js))
        ratio = projection(z, columns[~locked], np.array(r["old"]))
        if abs(20*np.log10(ref/(np.linalg.norm(z)*ratio))-r["upper"]) > 1e-10:
            raise ValueError("prior bound")
        steps = -.5*columns[-50:]*locked[-50:, None]
        if js[-50] != (first+159)//160:
            raise ValueError("alignment")
        low, full = suffix_bounds(z, steps)
        order = np.argsort((steps @ z.conj()).real, kind="stable")
        order = order[locked[-50:][order]]
        spectra = z+np.cumsum(steps[order], axis=0)
        needed = np.flatnonzero((spectra @ z.conj()).real <= limit*np.linalg.norm(z))
        feasible = np.flatnonzero(np.linalg.norm(spectra, axis=1) <= limit)
        def last(indices):
            return int(indices[-1]) if len(indices) else None
        rows.append(dict(index=i, minimum=int(needed[0]+1) if len(needed) else None,
                         witness=int(feasible[0]+1) if len(feasible) else None,
                         latest_full=last(np.flatnonzero(full <= limit)),
                         latest_possible=last(np.flatnonzero(low <= limit)),
                         full_db=(20*np.log10(ref/full)).tolist(),
                         minimum_norm_over_limit=(low/limit).tolist()))
    return dict(met=all(r["minimum"] and r["minimum"] > 1 and r["full_db"][0] >= 3
                        and (r["full_db"][20] >= 3 or r["minimum_norm_over_limit"][20] > 1)
                        for r in rows), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
