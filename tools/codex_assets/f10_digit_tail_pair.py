"""Offline decomposition of the post-speech change from 449 to 470."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_digit_spatial_gain import binaries, clips, evidence, measure, setups, waveform
from onset_sweep import bands


def replay(reference, original, candidate, archive, dry_run):
    if reference != "041d61e001b2356898d2668db5f9b2040c000cb6be12fed84b523eaeac41b73b":
        raise ValueError("evidence identity")
    scores = evidence("470.results", reference)["development"]["rows"]
    traces = evidence("464.results", "16ad8ccaf7ac676fe0e3624887c3ab1d058d94067c39a4dcd496e948ecc7f253")["development"]
    inputs = evidence("445.results", "b2cca865854803afc57c7518ba98bb963a3b3ae538240668f436b68031beb06d")["development"]["rows"]
    arms = (binaries(original, ["1db8448de23a2073e488432d3f016c1bdfa2b4bb683bcbf8e469d527308d3156","a3e6107a000d5db151b44d85fae19d497f5dd4ce48b786888d6d47fbe96d5676"]),
            binaries(candidate, ["7a57ed8c082c8476dde7f87449350a024e005e09cae962e21d38123132be5f76","1242c920c7b7835013bd99fe1e6030576d2a0b5e398fe5be0008ad283315aa29"]))
    audio = clips(archive)
    if any(len(x) != 160 for x in (scores, traces["rows"], inputs)) or len(audio) != 40:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(scores))
    setup = setups([])
    backgrounds = {}

    def render(k, pair, trace):
        action = np.zeros(330, bool)
        action[trace["action"]] = True
        outputs = [waveform(p, *setup[k, 0][:2], pair, action) for p in arms]
        for y in outputs:
            if np.flatnonzero(y[:, 160] > 0).tolist() != trace["eligible"]:
                raise ValueError("mask drift")
        return outputs

    for control in traces["background"]:
        k = control["k"]
        if control["action"] or control["request"]:
            raise ValueError("background control")
        backgrounds[k, control["fold"]] = render(k, setup[k, 0][2], control)
    if len(backgrounds) != 8:
        raise ValueError("background coverage")

    def test(item):
        old, trace, src = item
        key = {f: old[f] for f in ("index", "k", "peak", "fold")}
        if any(x[f] != v for f, v in key.items() for x in (trace, src)):
            raise ValueError("view drift")
        digest, x = audio[key["index"]]
        if digest != src["sha256"]:
            raise ValueError("audio identity")
        k = key["k"]
        bg, noise = setup[k, 0][2:4]
        start = 140*160+37
        voice = x*key["peak"]
        end = start+len(voice)
        first = (end+159)//160
        if (end, first) != (trace["end_sample"], trace["first_post"]):
            raise ValueError("alignment")
        pair = bg.copy()
        pair[start:end] += voice[:, None]
        mix = render(k, pair, trace)
        pure = backgrounds[k, key["fold"]]
        for y, r in zip(mix, (old, old["paired"])):
            if measure(y, pair, noise, start, voice) != r["metrics"]:
                raise ValueError("metric drift")
        sl = slice(end, end+8000)
        cut = (first+1)*160-end
        if not np.array_equal(pair[first*160:], bg[first*160:]):
            raise ValueError("overlap")
        a, b, u, v = [y[:, :160].astype(float).ravel()[sl] for y in (*mix, *pure)]
        d, control = b-a, v-u
        numerator = bands(noise[sl, 0])[0]

        def mid(y):
            return float(10*np.log10(numerator/bands(y)[0]))

        diff = np.flatnonzero(d != control)
        hops = slice(first, (end+8000+159)//160)
        mask_diff = np.flatnonzero(mix[0][hops, 160] != pure[0][hops, 160])
        return dict(**key, cut=cut, original=mid(a), test=mid(b),
                    overlap_only=mid(np.r_[b[:cut], a[cut:]]),
                    later_only=mid(np.r_[a[:cut], b[cut:]]),
                    background_change=mid(a+control),
                    background_late=mid(np.r_[b[:cut], a[cut:]+control[cut:]]),
                    pure_before=mid(u), pure_after=mid(v),
                    last_difference=int(diff[-1]) if diff.size else None,
                    mask_difference=(first+mask_diff).tolist(),
                    actions=[i for i in trace["action"] if first <= i < hops.stop])

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(test, zip(scores, traces["rows"], inputs)))
    failed = [r for r in rows if r["original"] >= 3 > r["test"]]
    if len(failed) != 18:
        raise ValueError("loss count")
    return dict(rows=rows, below={k: sum(r[k] < 3 for r in failed)
                                  for k in ("overlap_only", "later_only", "background_change",
                                            "background_late", "pure_before", "pure_after")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    for name in ("original", "candidate", "archive"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(replay(**vars(cli.parse_args())), allow_nan=False))
