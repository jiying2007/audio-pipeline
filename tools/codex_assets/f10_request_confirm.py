"""FE-F10-376. Causal consecutive confirmation before the dual timer."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from f10_joint_timer import check, evidence, labels


def lengths(request):
    run = np.zeros(request.shape, dtype=np.int32)
    for t in range(request.shape[1]):
        run[:, t] = request[:, t]*(1+run[:, t-1])
    return run


def evaluate(timer, pin, dry_run):
    programs = [timer, Path(str(timer)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["5b1b54911748004ef9ab1de7ac8af11d0f981285a1d483329f49c8cf403eab13","cf45bd3202eef5c4a2c686e0eaf1332411cab4b62f3d0e97913d84bab0b15640"]:
        raise ValueError("timer identity")
    margins = evidence("375.results", pin)["development"]["rows"]
    rows = evidence("374.results", "498b891930c22939a0d194aa9ae74490ed4b908303d4403fd8c3a5efafa15fd1")["development"]["rows"]
    anchor = evidence("373.results", "c973aaf1ce1a8d164a22c30e4b155f7b00872440d8c5cd546f25d8724c13c0d9")["development"]
    if len(rows) != 800 or len(margins) != 800 or len(anchor["rows"]) != 800:
        raise ValueError("coverage")
    for row, m, r in zip(rows, margins, anchor["rows"]):
        if not (row["i"] == m["i"] == r["index"] and row["offset"] == m["offset"] == r["offset"]):
            raise ValueError("order")
    codes = np.stack([np.frombuffer(zlib.decompress(bytes.fromhex(r["trace"])), "u1") for r in rows])
    if codes.shape != (800, 330) or codes.max() > 11:
        raise ValueError("code")
    mask = codes >> 2
    raw = codes % 4 != 0
    run = lengths(raw)
    if not np.array_equal(run[:, :159], lengths(raw[:, :159])):
        raise ValueError("prefix")
    if dry_run:
        return dict(count=len(rows))
    speech, post = zip(*(labels(r["start"], r["lead"]) for r in rows))
    speech = np.stack(speech)
    pos = np.stack(post)[:, :20]
    shifted = np.array([bool(r["offset"]) for r in rows])
    def timely(flags):
        return np.take_along_axis(flags, pos, axis=1).any(axis=1)
    def recent(flags, n):
        return np.lib.stride_tricks.sliding_window_view(
            np.pad(flags, ((0, 0), (n-1, 0))), n, axis=1).any(axis=2)
    results = []
    previous = mask > 0
    for n in range(1, 21):
        confirm = run >= n
        if not np.array_equal(confirm, ~recent(np.pad(~raw, ((0, 0), (n-1, 0)),
                                                        constant_values=True), n)[:, n-1:]):
            raise ValueError("run")
        a, b = (codes & 2 != 0) & confirm, (codes & 1 != 0) & confirm
        joint = a & b
        held = (mask > 0) & (recent(joint & (mask > 0), 18) | recent(b & ~a & (mask > 0), 20))
        active = held | (a & (mask > 0))
        if np.any(active & ~previous):
            raise ValueError("subset")
        previous = active
        signature = check(programs, zip(mask, joint, b, held))
        false = (confirm & speech).any(axis=1)
        error = (active & speech).any(axis=1)
        hit = timely(active)
        request = timely(confirm | active)
        if n == 1:
            baseline, prior = active, hit
            if signature != anchor["signature"] or any(
                    not np.array_equal(v, [r[k] for r in anchor["rows"]])
                    for k, v in (("false", false), ("error", error), ("hit", hit), ("timely", request))):
                raise ValueError("baseline")
        def stats(s):
            return dict(false=int(false[s].sum()), error=int(error[s].sum()),
                        hit=int(hit[s].sum()), timely=int(request[s].sum()),
                        lost=int((prior & ~hit & s).sum()),
                        changed=int((active[s] != baseline[s]).any(axis=1).sum()))
        results.append(dict(length=n, signature=signature, original=stats(~shifted), shift=stats(shifted)))
    return dict(results=results, eligible=[r["length"] for r in results
                if all(not r[g]["false"] and not r[g]["lost"] for g in ("original", "shift"))])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("timer", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
