"""FE-F10-243. Streaming two-channel band noise power, no gain or labels."""
import argparse
import json
from collections import defaultdict

import numpy as np

from f10_spatial_drop import RATE, evidence, setups, sources


def estimate(pair):
    if pair.ndim != 2 or pair.shape[1] != 2 or len(pair) % 160 or not np.isfinite(pair).all():
        raise ValueError("stereo hops")
    hops = np.pad(pair.astype("=f4"), ((160, 0), (0, 0))).reshape(-1, 160, 2)
    frames = np.concatenate((hops[:-1], hops[1:]), axis=1)
    window = np.sin(np.pi*np.arange(320)/320)
    bins = np.fft.rfft(frames*window[None, :, None], axis=1)[:, 20:68].reshape(-1, 4, 12, 2)
    cov = np.einsum("tbki,tbkj->tbij", bins, bins.conj())
    state = np.zeros((4, 2, 2), complex)
    for i, sample in enumerate(cov):
        state = .9*state + .1*sample
        cov[i] = state
    mono = cov[:, :, 0, 0].real
    other = cov[:, :, 1, 1].real
    low = .5*(mono+other-np.hypot(mono-other, 2*np.abs(cov[:, :, 0, 1])))
    return np.stack((mono, np.maximum(low, 0)), axis=2)


def check():
    pair = np.random.default_rng(243).normal(size=(32*160, 2))
    y = estimate(pair)
    if (estimate(pair*0).any() or not np.array_equal(y[:20], estimate(pair[:3200]))
            or not np.array_equal(y, estimate(pair*[1, -1]))):
        raise ValueError("silence, future or polarity")
    state = np.zeros((4, 2, 2), complex)
    prev = np.zeros((160, 2))
    for i, hop in enumerate(pair.astype("=f4").reshape(-1, 160, 2)):
        z = np.fft.rfft(np.vstack((prev, hop))*np.sin(np.pi*np.arange(320)/320)[:, None], axis=0)
        for b, block in enumerate(z[20:68].reshape(4, 12, 2)):
            state[b] = state[b]*.9 + .1*(block.T @ block.conj())
        prev = hop
        if not (np.allclose(y[i, :, 0], state[:, 0, 0].real, rtol=1e-12)
                and np.allclose(y[i, :, 1], np.linalg.eigvalsh(state)[:, 0], rtol=1e-12)):
            raise ValueError("streaming mismatch")


def db(x):
    return 10*np.log10(np.maximum(x, 1e-12))


def evaluate(dry_run):
    check()
    old = evidence("242.results", "90daccbf9ac8fd8340a6be205e683e37b0a500dfd41ee99811435153ba1f0e34")["development"]["rows"]
    hard = {r["index"] for r in old if r["missed"]}
    shift = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    if len(hard) != 21 or len(shift)+len(original) != 648:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=648, hard=len(hard))
    load = sources()
    fixtures = setups([])
    target = {k: db(estimate(fixtures[k, 0][3])[:, :, :1]) for k in (5, 13)}
    groups = defaultdict(list)
    rows, seen = [], {}
    for i, r in enumerate(shift+original):
        case, start = (5, 157*160+r["offset"]) if i < 136 else (r["case"], r["hop"]*160)
        pair, key = load(i)
        error = np.abs(db(estimate(pair))-target[case])
        # Frame t contains hops t-1 and t. Exclude partial overlap at each edge.
        first = (start+159)//160+1
        post = (start+RATE+159)//160+1
        speech = error[first:(start+RATE)//160]
        tail = error[post:post+20]
        if len(tail) != 20 or len(speech) not in (98, 99):
            raise ValueError("window")
        score = np.stack((speech.mean(axis=0), tail.mean(axis=0)))
        if key in seen:
            if seen[key] != (case, start, score.tolist()):
                raise ValueError("duplicate drift")
        else:
            groups[str(case)].append(score)
            seen[key] = case, start, score.tolist()
        if i in hard:
            groups["hard"].append(score)
        rows.append(dict(index=i, sha256=key, case=case, start=start, mae=score.tolist()))
    summary = {k: dict(n=len(v), mae=np.mean(v, axis=0).tolist()) for k, v in groups.items()}
    changes = np.array([summary[k]["mae"] for k in ("5", "13")])
    delta = changes[..., 1]-changes[..., 0]
    return dict(met=bool(np.all(delta <= 0) and np.any(delta[:, 0] < 0)),
                unique=len(seen), summary=summary, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(cli.parse_args().dry_run), allow_nan=False))
