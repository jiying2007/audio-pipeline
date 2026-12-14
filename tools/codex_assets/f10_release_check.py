"""FE-F10-252. Offline-only replay of labelled release timing."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gain_bound import evidence, mid, render, setups, sources


def evaluate(base, probe, dry_run):
    original, observers = [[p, Path(str(p)+"san")] for p in (base, probe)]
    pins = ["62de98ed15bcf04665166ec3bda4244a65c009c0da36d770df3d47b6bc31076e",
            "bca71b4fd11f01d8f2f17e5fcb408da1b90c094320ac27b79b9b12364cd98252",
            "ad5ee2d2c681d0c77ec09dfc5d95952f24d48f38230c882209ea3c5aeef03de7", "f8f5cab0e8f4f6a3097b8d7c49fbced1832aa23aa9c0581695e0e21c8b501028"]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in original+observers] != pins:
        raise ValueError("probe drift")
    prior = evidence("251.results", "000230d8c2101cbf6c2b82efdf73d72d2be87a32df440a4359db943f52ad178a")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    if len(prior) != 21:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(prior))
    for exe in observers:
        for arg in ("-1", "330", "1x", ""):
            p = subprocess.run([exe, arg], input=b"", capture_output=True, timeout=30)
            if p.returncode != 28 or p.stdout or p.stderr:
                raise ValueError("argument")
    load = sources()
    quiet, cal, _, noise, _, _ = setups([])[5, 1]
    header = quiet.astype("=f4").tobytes()+np.array([cal["background"], cal["high"]], "=f8").tobytes()

    def trial(r):
        i = r["index"]
        pair, key = load(i)
        x, digest = render(original, quiet, cal, pair)
        control, check = render(observers, quiet, cal, pair)
        if digest != key or check != key or x.tobytes() != control.tobytes():
            raise ValueError("control drift")
        first = inputs[i]["start"]+16000
        w = slice(first, first+8000)
        hops = np.pad(pair, ((0, 160), (0, 0))).astype("=f4").reshape(-1, 320)
        data = header+b"".join(b"\x01"+hop.tobytes() for hop in hops)
        rows = []
        for delay in sorted({0, 20, r["latest_full"], r["latest_full"]+1}):
            j = (first+159)//160+delay
            raw = None
            for exe in observers:
                p = subprocess.run([exe, str(j)], input=data, timeout=30, capture_output=True, check=True)
                if p.stderr or (raw is not None and raw != p.stdout):
                    raise ValueError("build drift")
                raw = p.stdout
            y = np.frombuffer(raw, "=f4").reshape(-1, 161)[1:]
            if x[:j].tobytes() != y[:j].tobytes() or not np.array_equal(x[:, 160], y[:, 160]):
                raise ValueError("prefix or decision drift")
            actual = 20*np.log10(np.linalg.norm(mid(noise[w, 0])) /
                                 np.linalg.norm(mid(y[:, :160].ravel()[w].astype(float))))
            expected = r["full_db"][delay]
            rows.append(dict(delay=delay, actual=actual, expected=expected,
                             met=bool(abs(actual-expected) <= .001 and (actual >= 3) == (expected >= 3))))
        return dict(index=i, trials=rows)

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(trial, prior))
    return dict(met=all(t["met"] for r in rows for t in r["trials"]), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
