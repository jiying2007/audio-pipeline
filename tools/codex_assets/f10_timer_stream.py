"""FE-F10-365. Compare streaming release and remaining time with finite windows."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_release_waves import evidence


def binaries(timer):
    programs = [timer, Path(str(timer)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != [
            "ff29a70d6565716d914b2c2c11809e073853ee1886b4fa9d0491052c3d5cb096",
            "77bcb945f74ad863d3c27ae46028c37ca57ca38ba05da6ec4ab7d2baf01f40bc"]:
        raise ValueError("timer identity")
    for program in programs:
        p = subprocess.run([program], input=b"\x0c", capture_output=True, timeout=15)
        if p.returncode != 5 or p.stdout or p.stderr:
            raise ValueError("invalid input")
    return programs


def stream(programs, mask, old, support):
    if (mask.shape != old.shape or mask.shape != support.shape or mask.ndim != 2
            or not np.isin(mask, [0, 1, 2]).all() or not np.isin(old, [0, 1]).all()
            or not np.isin(support, [0, 1]).all()):
        raise ValueError("shape or code")
    flags = 4*mask.astype("u1")+2*old.astype("u1")+support.astype("u1")
    buf = np.pad(flags, ((0, 0), (1, 0)), constant_values=255).tobytes()
    pulse = (mask > 0) & ~old.astype(bool) & support.astype(bool)
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(pulse, ((0, 0), (19, 0))), 20, axis=1)
    active = (mask > 0) & (windows.any(axis=2) | old.astype(bool))
    remaining = (windows*np.arange(20, dtype="u1")).max(axis=2)
    expected = np.stack((active, remaining), axis=2).astype("u1").tobytes()
    for program in programs:
        p = subprocess.run([program], input=buf, capture_output=True, timeout=15, check=True)
        if p.stdout != expected or p.stderr:
            raise ValueError("timer drift")
    return active, hashlib.sha256(expected).hexdigest()


def evaluate(timer, pin, dry_run):
    programs = binaries(timer)
    histories = evidence("356.results", "a156743281cecce6c72ef67dee9c02ee93c0d698e94cd78ab19bbc75d742635c")["development"]["histories"]
    pulses = evidence("361.results", "cb7fb70b5d517747bc935b114ee34d587b37a431204fcbf00ae8cf2bb4f2d7b5")["development"]["rows"]
    rows = evidence("364.results", pin)["development"]["rows"]
    if len(rows) != 640 or len(pulses) != 640 or len(histories) != 640:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(rows))
    bits = np.stack([np.frombuffer(bytes.fromhex(histories[str(r["index"])]), "u1") for r in rows])
    mask, old = bits >> 2, (bits & 2) != 0
    pulse = np.zeros_like(old)
    for j, r in enumerate(pulses):
        if rows[j]["index"] != r["index"]:
            raise ValueError("alignment")
        pulse[j, r["changed"]] = True
    baseline = (mask > 0) & (old | pulse)
    expected = baseline.copy()
    for j, r in enumerate(rows):
        expected[j, r["extra"]] = True
    active, digest = stream(programs, mask, old, pulse)
    # Values outside the effective trigger domain cannot affect state.
    alt, other = stream(programs, mask, old, pulse | old | (mask == 0))
    if (not np.array_equal(active, expected) or digest != other or not np.array_equal(alt, active)
            or np.any(pulse & (old | (mask == 0)))):
        raise ValueError("reference drift")
    return dict(hops=int(active.size), pulses=int(pulse.sum()), active=int(active.sum()),
                added=int((active & ~baseline).sum()), output=digest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("timer", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
