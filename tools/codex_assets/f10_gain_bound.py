"""FE-F10-250. Bound the attainable mid-band attenuation at fixed decisions."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_mask_coverage import evidence, render, setups, sources


def projection(base, columns, delta):
    power = np.vdot(base, base).real
    slopes = (columns @ base.conj()).real
    best = np.minimum(slopes*(-.5-delta), slopes*(-delta))
    return max(0., 1+best.sum()/power)


def check():
    base = np.array([2+1j, 1-3j])
    columns = np.array([[1+1j, 0], [-1, 1j], [0, 3]])
    delta = np.array([0., -.25, -.5])
    ratio = projection(base, columns, delta)
    values = [base+(np.array(v)-delta)@columns for v in itertools.product((0., -.5), repeat=3)]
    exact = min(np.vdot(base, v).real for v in values)/np.vdot(base, base).real
    if not np.isclose(ratio, exact) or any(np.linalg.norm(v) < ratio*np.linalg.norm(base)-1e-12 for v in values):
        raise ValueError("projection")


def trace(exes, quiet, cal, pair, frames):
    hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
    buf = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()
    buf += b"".join(b"\x01"+hop.tobytes() for hop in hops)
    raw = None
    for exe in exes:
        p = subprocess.run([exe], input=buf, capture_output=True, check=True, timeout=30)
        if p.stderr or (raw is not None and raw != p.stdout):
            raise ValueError("trace mismatch")
        raw = p.stdout
    data = np.frombuffer(raw, "=f4").reshape(-1, 162)[1:]
    delta = data[:, 161].astype(float)
    if data[:, :161].tobytes() != frames.tobytes() or not np.all((delta >= -.5) & (delta <= 0)):
        raise ValueError("observer drift")
    return delta


def mid(y):
    return np.fft.rfft(y*np.hanning(8000), axis=-1)[..., 500:1700]


def basis(pair, first, hops):
    x = np.pad(pair[:, 0].astype("=f4"), (0, 160))
    win = np.sin(np.pi*np.arange(320)/320)
    matrix = np.zeros((len(hops), 8000))
    for row, j in zip(matrix, hops):
        start = j*160
        bins = np.fft.rfft(x[start:start+320]*win)
        bins[:20] = bins[68:] = 0
        atom = np.fft.irfft(bins)*win
        a, b = max(first, start), min(first+8000, start+320)
        row[a-first:b-first] = atom[a-start:b-start]
    return matrix


def evaluate(base, new, old_trace, new_trace, dry_run):
    check()
    arms = [[p, Path(str(p)+"san")] for p in (base, new, old_trace, new_trace)]
    pins = ["62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252",
            "0d30bf6e723188d03763153452c2c8c0a9686c40ed9745d3bce6cd488f12c230", "021aae30e8c67ad6b281cb596851e18d43b16768db26b7d43c0705b23f8db5b6"] + ["19857cb4fb34cfabbef4389cda3eaab40e7be5a97cb2fef3de7d46357a6fd8ca","6451f0da32a21ed6f60719875ab447080dc247696bedfa560614e543c4bbed2c","892ff390baaef41a4de7df7c1ee2e7d1c76b6cffe21c4d489aa2713701a725c6","a97faa3d33086c32932377cab17e866a339498fd68a65e97cf950e0881c785b6"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for arm in arms for p in arm] != pins:
        raise ValueError("binary identity")
    prior = evidence("249.results", "0dd57ac54265f1acd610c4824bf4a946115447be016e4972083c02146260c579")["development"]["rows"]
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
        pair, digest = load(i)
        pair_out = [render(arm, quiet, cal, pair) for arm in arms[:2]]
        a, b = [v for v, _ in pair_out]
        if (digest != r["sha256"] or any(d != digest for _, d in pair_out)
                or not np.array_equal(a[:, 160], b[:, 160])):
            raise ValueError("input or mask")
        first = inputs[i]["start"]+16000
        w = slice(first, first+8000)
        js = np.arange(first//160-1, (first+8000+159)//160)
        hops = js[a[js, 160] == 0]
        deltas = [trace(arm, quiet, cal, pair, v)[hops] for arm, v in zip(arms[2:], (a, b))]
        old, candidate = deltas
        x, y = [v[:, :160].ravel()[w].astype(float) for v in (a, b)]
        atoms = basis(pair, first, hops)
        error = float(np.max(np.abs((candidate-old)@atoms-(y-x))))
        if error > .05:
            raise ValueError("waveform mismatch")
        ref = mid(x)
        ratio = projection(ref, mid(atoms), old)
        db = 20*np.log10(np.linalg.norm(mid(noise[w, 0]))/np.linalg.norm(ref))
        upper = db-20*np.log10(ratio) if ratio > 0 else None
        rows.append(dict(index=i, baseline=db, upper=upper, error=error, hops=hops.tolist(),
                         old=old.tolist(), candidate=candidate.tolist()))
    return dict(met=all(r["upper"] is not None and r["upper"] < 3 for r in rows), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "new", "old_trace", "new_trace"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
