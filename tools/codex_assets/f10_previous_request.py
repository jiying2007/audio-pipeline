"""FE-F10-378. Previous-mask permission before submitting raw requests."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zlib

import numpy as np

from f10_joint_timer import evidence, labels


def decisions(mask, request):
    previous = np.pad(mask[:, :-1], ((0, 0), (1, 0)))
    submit = np.where(previous > 0, request, 0)
    remaining = np.zeros_like(mask)
    for code, n in ((1, 20), (3, 18)):
        flags = (submit == code) & (mask > 0)
        for age in range(n):
            dst = remaining[:, age:]
            np.maximum(dst, flags[:, :dst.shape[1]]*(n-age), out=dst, casting="unsafe")
    active = (mask > 0) & ((remaining > 0) | (submit > 0))
    return submit, active, np.maximum(remaining, 1)-1


def evaluate(timer, pin, dry_run):
    programs = [timer, Path(str(timer)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["358f6f6955a1bc6de8b2c241895a4e9bdf8d473504591c1a00da9a8e9d235908","3955b1cdbaf94cb7f0a6f1a834e30780c6943779749857c05740993d51f1b1e8"]:
        raise ValueError("program")
    if evidence("377.results", pin)["development"]["pulses"] != 6512:
        raise ValueError("prior")
    rows = evidence("374.results", "498b891930c22939a0d194aa9ae74490ed4b908303d4403fd8c3a5efafa15fd1")["development"]["rows"]
    anchor = evidence("373.results", "c973aaf1ce1a8d164a22c30e4b155f7b00872440d8c5cd546f25d8724c13c0d9")["development"]
    codes = np.stack([np.frombuffer(zlib.decompress(bytes.fromhex(r["trace"])), "u1") for r in rows])
    if codes.shape != (800, 330) or codes.max() > 11 or len(anchor["rows"]) != 800:
        raise ValueError("coverage")
    mask, raw = codes >> 2, codes % 4
    submit, active, remaining = decisions(mask, raw)
    for x, y in zip((submit, active, remaining), decisions(mask[:, :159], raw[:, :159])):
        if not np.array_equal(x[:, :159], y):
            raise ValueError("prefix")
    if dry_run:
        return dict(count=len(rows))
    expected = np.stack((2*submit+active, remaining), axis=-1).astype("u1").tobytes()
    wire = np.pad(codes, ((0, 0), (1, 0)), constant_values=255).tobytes()
    for exe in programs:
        p = subprocess.run([exe], input=wire, capture_output=True, timeout=15, check=True)
        if p.stderr or p.stdout != expected:
            raise ValueError("timer")
        p = subprocess.run([exe], input=bytes([12]), capture_output=True, timeout=15)
        if p.returncode != 3 or p.stdout or p.stderr:
            raise ValueError("illegal code")
    from f10_trigger_interval import interval
    baseline = np.stack([interval(m, r == 3, r & 1 != 0, 18) | ((r >= 2) & (m > 0))
                         for m, r in zip(mask, raw)])
    speech, post = zip(*(labels(r["start"], r["lead"]) for r in rows))
    speech = np.stack(speech)
    w = np.stack(post)[:, :20]
    shifted = np.array([bool(r["offset"]) for r in rows])
    def timely(x):
        return np.take_along_axis(x, w, axis=1).any(axis=1)
    if not np.array_equal(timely(baseline), [r["hit"] for r in anchor["rows"]]):
        raise ValueError("baseline")
    def stats(s):
        def count(flags):
            return int(flags[s].any(axis=1).sum())
        return dict(raw=count((raw > 0) & speech), submitted=count((submit > 0) & speech),
                    errors=count(active & speech), changed=count(active != baseline),
                    removed=int(((submit != raw) & (mask > 0))[s].sum()),
                    request=int(timely(submit > 0)[s].sum()), hit=int(timely(active)[s].sum()),
                    kept=int((timely(active) & timely(baseline))[s].sum()),
                    reused=sum(bool(r["ok"]) for r, keep in zip(anchor["rows"], s & ~(active != baseline).any(axis=1)) if keep))
    return dict(original=stats(~shifted), shift=stats(shifted),
                changed=[[r["i"], r["offset"], np.flatnonzero(diff).tolist()]
                         for r, diff in zip(rows, active != baseline) if diff.any()],
                digest=hashlib.sha256(expected).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("timer", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
