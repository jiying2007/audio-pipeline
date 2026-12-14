"""FE-F10-377. Exact conflicts for uniform causal vetoes on existing pulses."""
import argparse
import json
import zlib

import numpy as np

from f10_joint_timer import evidence, labels


def evaluate(trace, pin, dry_run):
    rows = evidence("374.results", trace)["development"]["rows"]
    anchor = evidence("376.results", pin)["development"]["results"][0]
    codes = np.stack([np.frombuffer(zlib.decompress(bytes.fromhex(r["trace"])), "u1") for r in rows])
    if codes.shape != (800, 330) or codes.max() > 11 or anchor["length"] != 1:
        raise ValueError("coverage")
    mask = codes >> 2
    bits = codes % 4
    speech, post = zip(*(labels(r["start"], r["lead"]) for r in rows))
    errors = np.nonzero(np.stack(speech) & (bits > 0))
    pulse = (bits > 0) & (mask > 0)
    if len(errors[0]) != 97 or np.any(pulse[errors]):
        raise ValueError("error labels")
    shifted = np.array([bool(r["offset"]) for r in rows])
    start = np.stack(post)[:, 0]
    hop = np.arange(330)
    timely = (hop >= start[:, None]) & (hop < start[:, None]+20)
    base = (pulse & timely).any(axis=1)
    for group, select in (("original", ~shifted), ("shift", shifted)):
        if base[select].sum() != anchor[group]["hit"]:
            raise ValueError("direct coverage")
    if dry_run:
        return dict(errors=len(errors[0]), pulses=int(pulse.sum()))
    indices = np.nonzero(pulse)
    results = []
    for history in (False, True):
        # Previous mask is available before the current request is issued.
        past = np.pad(mask[:, :-1], ((0, 0), (1, 0)), constant_values=3)
        signal = bits+4*past if history else bits
        old = pulse.copy()
        for n in [*range(1, 21), 50, 100, 330]:
            windows = np.lib.stride_tricks.sliding_window_view(
                np.pad(signal, ((0, 0), (n-1, 0)), constant_values=255), n, axis=1)
            negative = {x.tobytes() for x in windows[errors]}
            blocked = np.zeros_like(pulse)
            blocked[indices] = [x.tobytes() in negative for x in windows[indices]]
            if np.any(blocked & ~old):
                raise ValueError("nonmonotone")
            old = blocked
            for i, t in zip(*errors):
                suffix = signal[i, max(0, t-n+1):t+1].tobytes()
                if bytes([255])*(n-len(suffix))+suffix != windows[i, t].tobytes():
                    raise ValueError("prefix")
            safe = pulse & ~blocked
            hold = np.lib.stride_tricks.sliding_window_view(
                np.pad(safe & (bits == 1), ((0, 0), (19, 0))), 20, axis=1).any(axis=2)
            joint = np.lib.stride_tricks.sliding_window_view(
                np.pad(safe & (bits == 3), ((0, 0), (17, 0))), 18, axis=1).any(axis=2)
            actual = safe | ((hold | joint) & (mask > 0))
            if actual[tuple(np.nonzero(np.stack(speech)))].any():
                raise ValueError("speech")
            hits = (actual & timely).any(axis=1)
            if np.any(hits & ~base):
                raise ValueError("outside baseline")
            results.append(dict(past_mask=history, length=n, keys=len(negative),
                                conflicts=int(blocked.sum()), affected=int(blocked.any(axis=1).sum()),
                                original=int(hits[~shifted].sum()), shift=int(hits[shifted].sum()),
                                direct=int((safe & timely).any(axis=1).sum())))
    return dict(pulses=len(indices[0]), results=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trace")
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
