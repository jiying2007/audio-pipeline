"""FE-F10-247. Reuse the packed stereo transform; verify all four bands."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_noise_balance import balanced, db, evaluate, evidence, sources


def run(exes, data, code=0):
    first = None
    for exe in exes:
        p = subprocess.run([exe], input=data, capture_output=True, timeout=30)
        if p.returncode != code or p.stderr or (first is not None and p.stdout != first):
            raise ValueError("stream protocol or sanitizer mismatch")
        first = p.stdout
    return first


def verify(probe, dry_run):
    exes = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in exes] != ["a1644c8fc9a5784070fddef673fc4911cccd7aa17d5b40f878234810ac202370","e209d5f5b5ff8669f1abc56b0b3ba6bcd75cf1454389df2a4bf4119551bab320"]:
        raise ValueError("binary drift")
    frozen = evidence("246.results", "9f2c58d1796add2d42e980b4522e89e514a5a049870bcb948c051d0da48247cc")["development"]
    if dry_run:
        return dict(views=len(frozen["rows"]))
    silence = bytes(330*320*4)
    for payload, code in [(b"x", 2), (silence[:1280], 2),
                          (np.full(320, np.nan, "=f4").tobytes(), 3)]:
        run(exes, payload, code)
    if run(exes, silence) != bytes(330*4*8):
        raise ValueError("silence")
    load = sources()
    def raw(i):
        return load(i)[0].astype("=f4").tobytes()

    first = raw(0)
    original = run(exes, first)
    if (run(exes, first+first) != original*2 or
            run(exes, first[:128000]+silence[128000:])[:3200] != original[:3200]):
        raise ValueError("state reset or future")
    outputs = []
    for start in range(0, 648, 12):
        buf = b"".join(raw(i) for i in range(start, start+12))
        y = np.frombuffer(run(exes, buf), "=f8").reshape(12, 330, 4)
        outputs.extend(y)
    errors = []

    def stream(pair, power):
        actual = outputs[len(errors)]
        errors.append(float(np.max(np.abs(db(actual)-db(balanced(pair, power))))))
        return actual

    report = evaluate(False, stream)
    if len(errors) != 648 or len(frozen["rows"]) != 648:
        raise ValueError("coverage")
    mae = max(float(np.max(np.abs(np.array(a["mae"])-b["mae"])))
              for a, b in zip(report["rows"], frozen["rows"]))
    report.update(group_gate=report["met"], max_db=max(errors), max_mae=mae, errors=errors)
    report["met"] = report["met"] and max(errors) <= .001 and mae <= .001
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(verify(**vars(cli.parse_args())), allow_nan=False))
