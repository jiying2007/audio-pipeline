"""FE-F10-255. Two development backgrounds, fixed cross-fitted release test."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_release_history import assess, basis, evidence, mid, render, setups, sources


def features(pair):
    hops = np.pad(pair.astype("=f4"), ((160, 160), (0, 0))).reshape(-1, 160, 2)
    frames = np.concatenate((hops[:-1], hops[1:]), axis=1)
    bins = np.fft.rfft(frames*np.sin(np.pi*np.arange(320)/320)[None, :, None], axis=1)
    def recent(x):
        pad = np.pad(x, ((9, 0),)+(x.ndim-1)*((0, 0),))
        return np.lib.stride_tricks.sliding_window_view(pad, 10, axis=0).sum(axis=-1)[1:]
    high = recent(np.mean(np.abs(bins[:, 68:150])**2, axis=1))
    bands = bins[:, 20:68].reshape(-1, 4, 12, 2)
    power = recent(np.mean(np.abs(bands)**2, axis=2))
    cross = recent(np.mean(bands[..., 0]*bands[..., 1].conj(), axis=2))
    ratio = np.log((power+1e-12)/(high[:, None, :]+1e-12))
    c = cross/np.sqrt((power[..., 0]+1e-12)*(power[..., 1]+1e-12))
    result = np.concatenate((ratio, c.real[..., None], c.imag[..., None]), axis=2)
    if not np.all(np.isfinite(result)) or np.max(np.abs(c)) > 1+1e-10:
        raise ValueError("feature range")
    return result.reshape(-1, 16)


def labels(start, lead):
    j = np.arange(330)
    speech = ((j*160 < 16000) & bool(lead)) | (((j+2)*160 > start) & (j*160 < start+16000))
    first = (start+16000+159)//160
    post = np.arange(first, first+50)
    if speech[post].any() or post[-1] >= 330:
        raise ValueError("label overlap")
    return speech, post


def fit(train):
    voice = np.concatenate([x[v] for x, v, _ in train])
    quiet = np.concatenate([x[p] for x, _, p in train])
    cov = (np.cov(voice.T)+np.cov(quiet.T))*.5
    w = np.linalg.solve(cov+.01*np.trace(cov)/16*np.eye(16), quiet.mean(0)-voice.mean(0))
    cutoff = max((x@w)[v].max() for x, v, _ in train)
    return w, cutoff


def evaluate(base, dry_run):
    arm = [base, Path(str(base)+"san")]
    pins = ["62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in arm] != pins:
        raise ValueError("identity")
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    prior = evidence("254.results", "9352ad6c8220887958b2e31e52792f31c39cc4704e31e26d9dc64b91bef88a34")["development"]["rows"]
    if len(inputs) != 648 or len(prior) != 21 or features(np.zeros((320, 2))).any():
        raise ValueError("fixture")
    if dry_run:
        return dict(views=len(inputs))
    load = sources()
    folds = {5: {}, 13: {}}
    for i, r in enumerate(inputs):
        pair, key = load(i)
        if r["sha256"] != key:
            raise ValueError("input")
        x = features(pair)
        if not np.array_equal(x[:159], features(pair[:160*160])[:159]):
            raise ValueError("future leakage")
        lead = 1 if i < 136 else original[i-136]["lead"]
        data = x, *labels(r["start"], lead)
        previous = folds[r["case"]].setdefault(key, data)
        if not all(np.array_equal(a, b) for a, b in zip(previous, data)):
            raise ValueError("duplicate drift")
    if folds[5].keys() & folds[13].keys() or [len(x) for x in folds.values()] != [384, 256]:
        raise ValueError("folds")
    rows, scores = [], {}
    for train, test in ((5, 13), (13, 5)):
        w, cutoff = fit(folds[train].values())
        held = [(key, x@w, v, p) for key, (x, v, p) in folds[test].items()]
        hindsight = max(z[v].max() for _, z, v, _ in held)
        errors = misses = bound = 0
        for key, z, v, p in held:
            release = z > cutoff
            scores[key] = release
            errors += int(release[v].any())
            misses += int(not release[p[:20]].any())
            bound += int(z[p[:20]].max() <= hindsight)
        rows.append(dict(train=train, test=test, views=len(held), false_views=errors,
                         misses=misses, hindsight_misses=bound, weights=w.tolist(), cutoff=cutoff))
    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    hard = []
    for r in prior:
        i = r["index"]
        pair, key = load(i)
        y, digest = render(arm, quiet, cal, pair)
        x, speech, post = folds[5][key]
        if digest != key or [f[0] for f in r["frames"]] != post[y[post, 160] != 0].tolist():
            raise ValueError("mask drift")
        selected = scores[key] & (y[:, 160] != 0)
        first = inputs[i]["start"]+16000
        window = slice(first, first+8000)
        z = mid(y[:, :160].ravel()[window].astype(float))
        ref = np.linalg.norm(mid(noise[window, 0]))
        steps = -.5*mid(basis(pair, first, post))*selected[post, None]
        low, db = assess(z, ref, steps)
        hard.append(dict(index=i, errors=int(selected[speech].sum()),
                         hits=np.flatnonzero(selected[post]).tolist(), lower_ratio=low, full_db=db))
    return dict(met=all(not r["false_views"] and not r["misses"] for r in rows)
                and all(not r["errors"] and r["hits"] and r["hits"][0] < 20 and r["full_db"] >= 3 for r in hard),
                folds=rows, hard=hard)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
