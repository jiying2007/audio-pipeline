"""FE-F10-312. Audit frozen weights and the two gate predicates."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_history_snapshot import IDS, RATE, REFERENCE, cases, paired
from f10_snapshot_gate_bound import ARMS, read


def digest(buf):
    return sha256(buf).hexdigest()


def measure(exes, buf, n, arm, check):
    def render(exe):
        p = subprocess.run([exe, str(n)], input=buf, capture_output=True, check=True, timeout=45)
        return p.stdout, p.stderr

    audio, trace = render(exes[0])
    if check and (audio, trace) != render(exes[1]):
        raise ValueError("sanitizer")
    i = ARMS.index(arm)
    size = 40 + 768*4
    if len(trace) != size*2:
        raise ValueError("trace size")
    part = trace[i*size:(i+1)*size]
    mic, error, confidence, repeated, active = np.frombuffer(part[:40], "=f8").tolist()
    if not (mic > 0 and error >= 0 and 0 <= confidence <= 1 and repeated == i):
        raise ValueError("gate inputs")
    ratio = error/mic
    eligible = ratio <= (4/8 if i else 3/16)
    coherent = confidence >= (7/8 if i else 9/16)
    if active != (eligible and coherent):
        raise ValueError("predicate mismatch")
    y = np.frombuffer(audio, "=f4").reshape(5, 400, 160)
    return (y[2+2*i, 200+n:205+n].astype(float), part[40:],
            dict(ratio=ratio, confidence=confidence, active=bool(active), eligible=eligible))


def main(probe, pin, dry_run):
    exes = [probe, Path(str(probe)+"san")]
    if [digest(p.read_bytes()) for p in exes] != [
            "b81407470d5822b1ffcd0a9b434d90b26f3f8e0d67c1c11a860063a88a2696a5",
            "67566dc11449592888366528fbac206266bf3563faf70268ec03c9adce903a6b"]:
        raise ValueError("binary drift")
    tests = read(311, pin)["rows"]
    raw = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if digest(raw) != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("input drift")
    pins = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
            for r in json.loads(raw)["stress"]["rows"]}
    sources = {c["case"]: (int((c["window_sec"][0]-.5)*RATE), mic, ref)
               for c, _, mic, ref in cases(IDS)}
    clean, rows, seen = {}, [], set()
    for test in tests:
        k, arm, onset = tuple(test["key"]), test["arm"], test["onset"]
        case, ch, n = k
        start, mic, ref = sources[case]
        region = slice(start, start+64000)
        data = np.column_stack((mic[region, ch].reshape(-1, 160),
                                ref[region].reshape(-1, 160))).astype("=i2")
        original = data.tobytes()
        if pins[k] != digest(original):
            raise ValueError("original drift")
        times = np.arange(32000-160*(200+n-onset), 32800)/RATE
        chirp = np.rint(750*np.sin(2*np.pi*(211*times+13*times**2))).reshape(-1, 160)
        mix = data.astype(float)
        mix[onset:205+n, :160] += chirp
        buf = mix.astype("=i2").tobytes()
        if digest(buf) != test["mix"]:
            raise ValueError("mix drift")
        seen.add((k, arm, onset))
        if dry_run:
            continue
        if (k, arm) not in clean:
            clean[k, arm] = measure(exes, original, n, arm, True)
        y, w, a = clean[k, arm]
        z, v, b = measure(exes, buf, n, arm, onset in (160, 190))
        if paired(z-y, chirp[-5:]/32768.) != test["candidate"]:
            raise ValueError("score drift")
        expected = onset == 190
        matches = (w == v and a["confidence"] == b["confidence"] and a["active"]
                   and b["active"] == expected and b["eligible"] == expected)
        rows.append(dict(key=k, arm=arm, onset=onset, original=a, mixed=b,
                         same_weights=w == v, matched=matches))
    if len(seen) != 24 or len(tests) != 24:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(seen))
    return dict(rows=rows, met=len(clean) == 6 and all(r["matched"] for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(cli.parse_args())), allow_nan=False))
