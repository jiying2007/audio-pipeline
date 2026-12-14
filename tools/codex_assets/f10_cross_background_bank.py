"""FE-F10-325. Cross-background upper envelope of speech protection."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

from f10_coherence_fusion_bound import (admissible, assess, basis, evidence, labels,
                                       mid, predictor, render, setups, sources)

LENGTHS = (1, 2, 5, 10, 20, 30, 50, 100)


def history(scores):
    pad = np.pad(scores, ((99, 0), (0, 0)))
    return np.lib.stride_tricks.sliding_window_view(pad, 100, axis=0)[:, :, ::-1]


def longest(bank, point):
    # Reject a witness as soon as either coordinate falls below the query.
    indices = np.flatnonzero((bank[0, 0] >= point[0, 0]) & (bank[0, 1] >= point[1, 0]))
    for k in range(1, bank.shape[0]):
        if not len(indices):
            return k-1
        indices = indices[(bank[k, 0, indices] >= point[0, k]) &
                          (bank[k, 1, indices] >= point[1, k])]
    return bank.shape[0] if len(indices) else bank.shape[0]-1


def self_test():
    rng = np.random.default_rng(325)
    x = rng.integers(-2, 3, (123, 2))
    h = history(x)
    if not np.array_equal(history(x[:101]), h[:101]) or not np.array_equal(h[101], x[2:102][::-1].T):
        raise ValueError("prefix")
    b = h[::4]
    packed = b.transpose(2, 1, 0).copy()
    spans = np.array([longest(packed, p) for p in h])
    for n in range(1, 101):
        expected = admissible(h[:, :, :n].reshape(len(h), -1), b[:, :, :n].reshape(len(b), -1))
        if not np.array_equal(spans < n, expected):
            raise ValueError("dominance")


def evaluate(base, center, coherence, dry_run):
    self_test()
    arm = [base, Path(str(base)+"san")]
    if [sha256(p.read_bytes()).hexdigest() for p in arm] != [
            "62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252"]:
        raise ValueError("program drift")
    models = [predictor(center, "257",
                        "e258a7c0522fccb3680dea4f2debea6e83735ccf14a5e4772fed480cf583d1d1",
                        "149f1af168aa3ad3357b3be6234a2521e811f3f27641720355a2c9463cffd794"),
              predictor(coherence, "319",
                        "38656d1d358e5714d57777d570958bf79f43a3b8f267fc330c486b1a7ac236ec",
                        "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d")]
    def score(pair):
        x = np.column_stack([feature(pair) @ np.asarray(fold["weights"]) for feature, fold, _ in models])
        if not np.isfinite(x).all():
            raise ValueError("nonfinite score")
        return history(x)

    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    prior = evidence("324.results", "7cb527490079c8d9c6238892e9804e9f7fff75610965abe9d365372c7cb91141")["development"]["rows"]
    if len(prior) != 21 or any(set(m[2]) != {r["index"] for r in prior} for m in models):
        raise ValueError("hard set")
    if dry_run:
        return dict(views=len(prior))
    load = sources()
    train = {}
    for i, r in enumerate(inputs):
        if r["case"] != 13:
            continue
        pair, key = load(i)
        lead = 1 if i < 136 else original[i-136]["lead"]
        voice, _ = labels(r["start"], lead)
        values = score(pair)[voice]
        if key != r["sha256"] or not np.array_equal(train.setdefault(key, values), values):
            raise ValueError("training identity")
    if len(train) != 256 or set(train) & {r["sha256"] for r in inputs if r["case"] == 5}:
        raise ValueError("split")
    bank = np.concatenate(list(train.values())).transpose(2, 1, 0).copy()
    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    rows, unique = [], {}
    for old in prior:
        i = old["index"]
        pair, key = load(i)
        y, digest = render(arm, quiet, cal, pair)
        if inputs[i]["case"] != 5 or key != digest or key != inputs[i]["sha256"]:
            raise ValueError("test identity")
        start = inputs[i]["start"]
        voice, post = labels(start, True)
        active = y[:, 160] != 0
        speech = np.flatnonzero(voice & active)
        if len(speech) != old["voice"]:
            raise ValueError("mask")
        x = score(pair)
        spans = np.array([longest(bank, p) for p in x[np.r_[speech, post]]])
        v, q = spans[:len(speech)], spans[len(speech):]
        window = slice(start+16000, start+24000)
        z = mid(y[:, :160].ravel()[window].astype(float))
        ref = np.linalg.norm(mid(noise[window, 0]))
        steps = -.5*mid(basis(pair, window.start, post))
        values = {}
        for n in LENGTHS:
            allow = active[post] & (q < n)
            db = assess(z, ref, steps*allow[:, None])[1]
            values[n] = dict(errors=int((v < n).sum()), timely=bool(allow[:20].any()), db=db)
        data = dict(speech=speech.tolist(), spans=spans.tolist(), results=values)
        if unique.setdefault(key, data) != data:
            raise ValueError("alias")
        rows.append(dict(index=i, **data))
    if len(unique) != 18 or sum(len(r["speech"]) for r in unique.values()) != 2709:
        raise ValueError("coverage")
    summary = {}
    for n in LENGTHS:
        a = [r["results"][n] for r in unique.values()]
        summary[n] = dict(errors=sum(t["errors"] for t in a), failed=sum(t["errors"] > 0 for t in a),
                          timely=sum(t["timely"] for t in a), mid=sum(t["db"] >= 3 for t in a),
                          passed=sum(not t["errors"] and t["timely"] and t["db"] >= 3 for t in a))
    return dict(met=summary[100]["passed"] == 18, summary=summary, train_hops=bank.shape[-1], rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "center", "coherence"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
