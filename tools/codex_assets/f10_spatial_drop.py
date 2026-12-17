"""FE-F10-242. Causal four-band covariance drop on frozen dominance witnesses."""
import argparse
import hashlib
import json

import numpy as np

from f10_spectral_bound import RATE, evidence, setups, spectrum, variants


def spatial_drop(pair, verify=False):
    if pair.ndim != 2 or pair.shape[1] != 2 or len(pair) % 160 or not np.isfinite(pair).all():
        raise ValueError("expected complete finite stereo hops")
    hops = np.pad(pair.astype("=f4"), ((160, 160), (0, 0))).reshape(-1, 160, 2)
    window = np.sin(np.pi*np.arange(320)/320)
    # Output j consumes hops j and j+1, exactly as in the frozen detector.
    frames = np.concatenate((hops[:-1], hops[1:]), axis=1)
    bins = np.fft.rfft(frames*window[None, :, None], axis=1)[:, 20:68].reshape(-1, 4, 12, 2)
    cov = np.einsum("tbki,tbkj->tbij", bins, bins.conj())
    pad = np.pad(cov, ((19, 0), (0, 0), (0, 0), (0, 0)))
    means = np.lib.stride_tricks.sliding_window_view(pad, 10, axis=0).mean(axis=-1)
    old, recent = means[:-10], means[10:]
    diff = old - recent
    x, y = diff[:, :, 0, 0].real, diff[:, :, 1, 1].real
    peak = (x+y+np.hypot(x-y, 2*np.abs(diff[:, :, 0, 1])))*.5
    if verify and not np.allclose(peak, np.linalg.eigvalsh(diff)[..., 1], rtol=1e-10, atol=1e-7):
        raise ValueError("eigenvalue")
    denom = old.trace(axis1=2, axis2=3).real.sum(axis=1)
    score = np.divide(np.maximum(peak, 0).sum(axis=1), denom,
                      out=np.zeros_like(denom), where=denom > 0)
    if not np.all(np.isfinite(score) & (score >= 0) & (score <= 1+1e-12)):
        raise ValueError("energy bound")
    return score[1:]


def check():
    x = np.sin(2*np.pi*32*np.arange(48*160)/320)
    pair = np.column_stack((x, -x))
    if spatial_drop(pair*0).any():
        raise ValueError("silence")
    stationary = spatial_drop(pair, True)
    pair[25*160:] = 0
    falling = spatial_drop(pair, True)
    if (not np.array_equal(stationary[:24], falling[:24]) or falling[34] < .99
            or not np.allclose(falling, spatial_drop(pair*[1, -1]))):
        raise ValueError("prefix, energy loss or polarity")


def sources():
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    shift = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]["rows"]
    keys = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    if len(shift) != 136 or len(keys) != 136 or len(original) != 512:
        raise ValueError("input coverage")
    setup = setups([])

    def load(i):
        if i < 136:
            r = shift[i]
            case, lead, kind, scale, start = 5, 1, 1, .5, 157*160+r["offset"]
        else:
            r = original[i-136]
            case, lead, start = r["case"], r["lead"], r["hop"]*160
            kind, scale = ("original", "mid").index(r["kind"]), r["scale"]
        _, _, bg, _, _, voices = setup[case, lead]
        v = scale*voices[kind]
        pair = bg.copy()
        pair[start:start+RATE] += np.column_stack((v, dict(variants(v))[r["mode"]]))
        hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
        digest = hashlib.sha256(b"".join(b"\x01"+hop.tobytes() for hop in hops)).hexdigest()
        if digest != (keys+original)[i]["sha256"]:
            raise ValueError("input drift")
        return pair, digest
    return load


def evaluate(dry_run):
    check()
    rows = evidence("230.results", "244e0d5f920d65b07a4e72c488b330688efc3e56b433989ed494d187ee7a66da")["development"]["rows"]
    indices = {r["index"] for r in rows} | {w[0] for r in rows for _, _, _, w in r["frames"]}
    if len(rows) != 25 or sum(len(r["frames"]) for r in rows) != 476:
        raise ValueError("frame coverage")
    if dry_run:
        return dict(views=len(indices))
    load = sources()
    scores, h, hashes = {}, {}, {}
    for i in sorted(indices):
        pair, hashes[i] = load(i)
        scores[i] = spatial_drop(pair)
        h[i] = spectrum(pair)[0]
    results = []
    for r in rows:
        i = r["index"]
        frames = []
        for j, value, _, (a, b, _, _, _, ref) in r["frames"]:
            if h[i][j] != value or h[a][b] != ref:
                raise ValueError("spectral alignment")
            frames.append([j, scores[i][j], a, b, scores[a][b]])
        results.append(dict(index=i, frames=frames, missed=all(f[1] <= f[4] for f in frames)))
    remaining = [hashes[r["index"]] for r in results if r["missed"]]
    return dict(met=not remaining, missed=len(remaining), unique=len(set(remaining)),
                retained=sum(1 for r in results for f in r["frames"] if f[1] <= f[4]),
                hashes=hashes, rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(cli.parse_args().dry_run), allow_nan=False))
