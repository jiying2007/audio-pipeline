"""FE-F10-230. Test input collisions and a mid-band concentration bound."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_phase_controls import RATE, evidence, setups, variants
from f10_phase_ratio import trace
from f10_temporal_bound import audit, check, points


from f10_coherence_bound import bound, coherence, self_test


def spectrum(pair):
    hops = np.pad(pair.astype("=f4"), ((9*160, 160), (0, 0))).reshape(-1, 160, 2)
    frames = np.concatenate((hops[8:-1, :, 0], hops[9:, :, 0]), axis=1)
    bins = np.fft.rfft(frames*np.sin(np.pi*np.arange(320)/320), axis=1)[:, 20:68]
    power = np.pad(np.abs(bins)**2, ((9, 0), (0, 0)))
    energy = np.lib.stride_tricks.sliding_window_view(power, 10, axis=0).sum(axis=2)
    denom = energy.sum(axis=1)**2
    h = np.divide((energy**2).sum(axis=1), denom, out=np.ones_like(denom), where=denom > 0)
    if not np.all(np.isfinite(h) & (h >= 1/48-1e-12) & (h <= 1+1e-12)):
        raise ValueError("concentration bounds")
    return h[1:], hops


def check_spectrum():
    tone = np.sin(2*np.pi*32*np.arange(32*160)/320)
    pair = np.column_stack((tone, tone))
    values, hops = spectrum(pair)
    if (len(values) != 32 or not np.all(values[10:30] > .5)
            or not np.all(spectrum(pair*0)[0] == 1)
            or not np.array_equal(hops[9:20].ravel(), pair[:11*160].astype("=f4").ravel())):
        raise ValueError("spectral fixture")
    pair[20*160:] = 0
    if not np.array_equal(values[:19], spectrum(pair)[0][:19]):
        raise ValueError("future leakage")


def resolve(streams, features, prior, spectral, hashes):
    groups, targets, collisions = {}, {}, {}
    for r in prior:
        if r["missed"]:
            i = r["index"]
            for _, _, _, _, j in streams[i][1]:
                window = spectral[i][1][j:j+11].tobytes()
                targets.setdefault(hashlib.sha256(window).digest(), []).append((i, j))
    for speech, _ in streams:
        for g, x, y, i, j in speech:
            window = spectral[i][1][j:j+11].tobytes()
            for a, b in targets.get(hashlib.sha256(window).digest(), []):
                if spectral[a][1][b:b+11].tobytes() == window:
                    collisions.setdefault((a, b), [i, j])
            groups.setdefault(g, []).append((x, y, features[i][j], spectral[i][0][j], i, j))
    arrays = {g: np.array(v).T for g, v in groups.items()}
    results = []
    for r in prior:
        if not r["missed"]:
            continue
        i = r["index"]
        frames = []
        for g, x, y, _, j in streams[i][1]:
            h = spectral[i][0][j]
            a, b, z, u, inputs, hops = arrays[g]
            hits = np.flatnonzero((a <= x) & (b >= y) & (z <= features[i][j]) & (u <= h))
            hit = None
            if len(hits):
                k = hits[0]
                hit = [int(inputs[k]), int(hops[k]), a[k], b[k], z[k], u[k]]
            frames.append([j, h, collisions.get((i, j)), hit])
        results.append(dict(index=i, label=r["label"], frames=frames,
                            missed=all(f[-1] is not None for f in frames)))
    remaining = [hashes[r["index"]] for r in results if r["missed"]]
    return dict(met=not remaining, missed=len(remaining), unique=len(set(remaining)),
                checked=sum(len(r["frames"]) for r in results), collisions=len(collisions), rows=results)


def evaluate(parent, probe, dry_run):
    check()
    self_test()
    check_spectrum()
    prior_result = evidence("222.results", "1a21bfff0ee7419ca05a36aa8b83b3f6b9ffca8f36331ce073a2da7c798099c6")["development"]
    frozen = evidence("219.results", "5d05b38e2b5e1d8c9617251bd41b5608ff9faefda630d1ec75d36d4dddc69505")["development"]
    base = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    source = evidence("211.results", "45a38d5a052430bbb2d7a8dc0668cfc59bcd606c4707db46610f96382b23aa81")["development"]["rows"]
    keys = evidence("122.results", "53600d7d73a5b48ef984212ebd0652f4633248e8c8b82a968edcebea7afd014d")["development"]["rows"]
    scores = evidence("178.results", "0eee4a369be9e47bbcb97015182d9364c398668c89f5b75f29a83ab470810eb4")["development"]["rows"]
    prior = evidence("218.results", "027fcd43b216bbf4942b74283721e1a986f6b562890b1b71fac10634b1bbb022")["development"]["rows"]
    binaries, probes = [[p, Path(str(p)+"san")] for p in (parent, probe)]
    expected = [s.split()[0] for s in base["binary_sha256"].splitlines()]
    expected += ["7178cec332678703093b1059ae75d80f438f8a8f50cbe2e1cff34cd4056aac82","edfc7b4e59ebb39591c967d2472ac0b8c6ae456440888b12d0cc8a8230af962a"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries+probes] != expected:
        raise ValueError("program identity")
    failures = [i+136 for i, s in enumerate(scores) if s["end"][0] < 3]
    if not (len(source) == len(keys) == len(prior) == 136 and len(original) == len(scores) == 512
            and len(failures) == 110 and all(r["scores"]["end"][0] < 3 for r in source)):
        raise ValueError("coverage")
    hashes = [r["sha256"] for r in keys+original]
    if dry_run:
        return dict(views=len(hashes), unique=len(set(hashes)))
    setup = setups([binaries])

    def trial(i):
        if i < 136:
            r = source[i]
            case, lead, kind, scale, start = 5, 1, 1, .5, 157*160+r["offset"]
        else:
            r = original[i-136]
            case, lead, start = r["case"], r["lead"], r["hop"]*160
            kind, scale = ("original", "mid").index(r["kind"]), r["scale"]
        quiet, cal, bg, _, _, voices = setup[case, lead]
        v = scale*voices[kind]
        pair = bg.copy()
        pair[start:start+RATE] += np.column_stack((v, dict(variants(v))[r["mode"]]))
        states, key = trace(binaries, probes, quiet, cal, pair)
        if key != hashes[i]:
            raise ValueError("stimulus drift")
        label = [case, lead, kind, scale, r["mode"], start]
        return points(states, i, start, lead, True), coherence(pair), label, spectrum(pair)

    with ThreadPoolExecutor(max_workers=3) as pool:
        streams, features, labels, spectral = zip(*pool.map(trial, range(len(hashes))))
    old = audit(streams, list(range(136))+failures)
    if old["rows"] != frozen["rows"] or old["missed"] != 34:
        raise ValueError("temporal witness drift")
    if bound(streams, features, old["rows"], labels) != prior_result:
        raise ValueError("coherence witness drift")
    return resolve(streams, features, prior_result["rows"], spectral, hashes)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False, separators=(",", ":")))
