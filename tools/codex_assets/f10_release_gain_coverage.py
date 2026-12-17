"""FE-F10-362. Time coverage versus adjustable mid-band attenuation."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_gain_bound import basis, mid
from f10_release_waves import evidence, measure, passed, setups, sources, waveform


def bound(y, atoms):
    norm = np.linalg.norm(y)
    if norm == 0:
        raise ValueError("zero spectrum")
    slopes = (atoms @ y.conj()).real/norm
    return max(0., norm-.5*np.abs(slopes).sum())


def columns(pair, first, js):
    window = np.sin(np.pi*np.arange(320)/320)
    x = np.pad(pair[:, 0].astype("=f4"), (0, 160))
    bins = np.arange(20, 68)
    matrix = np.zeros((len(js), len(bins), 8000))
    for row, j in zip(matrix, js):
        offset = j*160-first
        spectrum = np.fft.rfft(x[j*160:j*160+320]*window)
        parts = np.zeros((48, 161), dtype=complex)
        parts[np.arange(48), bins] = spectrum[bins]
        length = min(320, 8000-offset)
        row[:, offset:offset+length] = (np.fft.irfft(parts)*window)[:, :length]
    if not np.allclose(matrix.sum(axis=1), basis(pair, first, js), rtol=0, atol=1e-9):
        raise ValueError("synthesis")
    return mid(matrix.reshape(-1, 8000))


def fixtures(probe, pin):
    programs = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != [
            "1e723bed03cf6f0adf0a8c52bf251f59a2ab9eb647e4c1a5cdaf8e78df56694e", "9ddd24befb921a55b46cdf333d4745007129710d031aa062772b1f6920c7dedd"]:
        raise ValueError("probe identity")
    records = evidence("361.results", pin)["development"]["rows"]
    histories = evidence("356.results", "a156743281cecce6c72ef67dee9c02ee93c0d698e94cd78ab19bbc75d742635c")["development"]["histories"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    return programs, records, histories, original


def prepare(row, histories, original, load, setup):
    i = row["index"]
    r = original[i-136]
    quiet, cal, _, noise, _, voices = setup[r["case"], r["lead"]]
    voice = r["scale"]*voices[("original", "mid").index(r["kind"])]
    pair, digest = load(i)
    bits = np.frombuffer(bytes.fromhex(histories[str(i)]), "u1")
    mask = bits >> 2
    selected = ((bits & 2) != 0) & (mask != 0)
    selected[row["changed"]] = True
    start = 160*r["hop"]
    post = np.arange(r["hop"]+100, r["hop"]+150)
    if (digest != r["sha256"] or np.any(selected & (mask == 0))
            or np.flatnonzero(selected[post]).tolist() != row["new"]["hits"]):
        raise ValueError("alignment")
    return (quiet, cal, pair), noise, voice, start, post, mask, selected


def evaluate(probe, pin, dry_run):
    programs, records, histories, original = fixtures(probe, pin)
    focus = [r for r in records if r["new"]["hit"] and not r["old"]["hit"]]
    if len(focus) != 8 or bound(np.array([3.+4j]), np.array([[3.+4j], [4.-3j]])) != 2.5:
        raise ValueError("bound fixture")
    if dry_run:
        return dict(views=len(focus))
    load, setup = sources(), setups([])
    rows = []
    for row in focus:
        args, noise, voice, start, post, mask, selected = prepare(row, histories, original, load, setup)
        first = start+16000
        w = slice(first, first+8000)
        def replay(flags):
            frames = waveform(programs, *args, flags)
            if not np.array_equal(frames[:, 160], mask):
                raise ValueError("mask")
            return frames, measure(frames, args[2], noise, start, voice)
        y, score = replay(selected)
        if score != row["new"]["score"]:
            raise ValueError("361 drift")
        expanded = selected.copy()
        expanded[post] = mask[post] != 0
        full, candidate = replay(expanded)
        off = selected.copy()
        off[post] = False
        zero, _ = replay(off)
        if any(t[:post[0]].tobytes() != y[:post[0]].tobytes() for t in (zero, full)):
            raise ValueError("prefix")
        js = post[selected[post]]
        atoms = columns(args[2], first, js)
        target = np.linalg.norm(mid(noise[w, 0]))
        actual = mid(y[:, :160].ravel()[w].astype(float))
        origin = mid(zero[:, :160].ravel()[w].astype(float))
        center = origin-.5*atoms.sum(axis=0)
        residual = np.linalg.norm(center-actual)/target
        lower = bound(center, atoms)
        if (residual > 1e-5 or lower <= 0
                or np.linalg.norm(origin-atoms.sum(axis=0)) < lower-1e-8
                or np.linalg.norm(origin) < lower-1e-8):
            raise ValueError("projection or reconstruction")
        rows.append(dict(index=row["index"], hits=len(js), available=int(expanded[post].sum()),
                         baseline=score, full=candidate, full_pass=all(passed(candidate)),
                         relative_residual=float(residual), upper_db=float(20*np.log10(target/lower))))
    return dict(rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
