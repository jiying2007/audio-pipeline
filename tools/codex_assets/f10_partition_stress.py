"""FE-F10-311. Sustained speech on every changed short-gap recovery view."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from f10_history_snapshot import IDS, RATE, REFERENCE, cases, deviation, paired, run
from f10_interval_bound import recovery
from f10_snapshot_gate_bound import ARMS, index, read


def digest(buf):
    return sha256(buf).hexdigest()


def main(base, probe, pin, dry_run):
    programs = [(p, Path(str(p)+"san")) for p in (base, probe)]
    if [digest(p.read_bytes()) for pair in programs for p in pair] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "60111cf082c9a48a1a83bd99c08b47fd8fbf7c27779b23464599a4d16a145f89",
            "14a8cb630ee0cccdc78bb93d1c02d6f960552cf4ee40b59680e7e958fe9bcb90",
            "bfff8fb7bdf1502d4dd9f12770a8dbe73fad27cab9685d68bf7b188bddf44edb"]:
        raise ValueError("binary drift")
    old = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea"))
    new = recovery(read(308, pin))
    anchors = index(read(295, "26ec5eca793dfb5f68fc0b3deff05edf8deb46cfe68ef6a0d9e7a669444efd4d")["pre"]["rows"], set(old))
    source = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if digest(source) != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("source drift")
    pins = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
            for r in json.loads(source)["stress"]["rows"]}
    changed = [(k, a, i) for k in sorted(old) for a, i in zip(ARMS, (2, 4))
               if old[k][a]["total"] != new[k][a]["total"]]
    if len(changed) != 6:
        raise ValueError("coverage")
    sources = {case["case"]: (int((case["window_sec"][0]-.5)*RATE), mic, ref)
               for case, _, mic, ref in cases(IDS)}
    rows = []
    for k, a, i in changed:
        case, ch, n = k
        start, mic, ref = sources[case]
        region = slice(start, start+64000)
        raw = np.column_stack((mic[region, ch].reshape(-1, 160),
                               ref[region].reshape(-1, 160))).astype("=i2")
        if digest(raw.tobytes()) != pins[k]:
            raise ValueError("source identity")
        end = 200+n
        window = slice(end, end+5)

        def render(data, checked):
            pair = []
            for normal, san in programs:
                y = run(normal, data, n)
                if checked and run(san, data, n).tobytes() != y.tobytes():
                    raise ValueError("sanitizer")
                pair.append(y)
            u, v = pair
            if (not np.array_equal(u[[0, 1, 3]], v[[0, 1, 3]]) or
                    not np.array_equal(u[:, end+5:], v[:, end+5:])):
                raise ValueError("control or late drift")
            return pair

        if not dry_run:
            clean = render(raw.tobytes(), True)
            for y, anchor in zip(clean, (old, new)):
                for name, lo, hi in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                    if deviation(y[0], y[i-1], y[i], slice(end+lo, end+hi)) != anchor[k][a][name]:
                        raise ValueError("recovery anchor")
            b, c = [y[i, window] for y in clean]
            if np.array_equal(b, c):
                raise ValueError("inactive view")
        for onset in (160, 175, 176, 190):
            times = np.arange(32000-160*(end-onset), 32800)/RATE
            chirp = np.rint(750*np.sin(2*np.pi*(211*times+13*times**2))).reshape(-1, 160)
            x = chirp[-5:]/32768.
            data = raw.astype(float)
            data[onset:end+5, :160] += chirp
            if not np.array_equal(data, data.astype("=i2")):
                raise ValueError("range")
            buf = data.astype("=i2").tobytes()
            if onset == 190 and digest(buf) != anchors[k]["mix"]:
                raise ValueError("mix anchor")
            if dry_run:
                continue
            mixed = render(buf, onset in (160, 190))
            if any(not np.array_equal(u[:, :onset], v[:, :onset]) for u, v in zip(clean, mixed)):
                raise ValueError("prefix")
            u, v = [y[i, window] for y in mixed]
            p, q = paired(u-b, x), paired(v-c, x)
            if onset == 190 and p != anchors[k]["baseline"][a]:
                raise ValueError("baseline")
            diff = np.abs((v-c)-(u-b))
            bound = np.spacing(np.abs(np.stack((v, c))).astype("=f4")).astype(float).sum(0)
            rows.append(dict(key=k, arm=a, onset=onset, mix=digest(buf), baseline=p, candidate=q,
                             identical_mixed=bool(np.array_equal(u, v)),
                             beyond=int((diff > bound).sum()), maximum=float(diff.max())))
    if dry_run:
        return dict(pairs=len(changed)*4)
    if len(rows) != 24:
        raise ValueError("missing results")
    return dict(rows=rows, met=all(not r["beyond"] and r["candidate"]["error"] <=
                                   r["baseline"]["error"] for r in rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(cli.parse_args())), allow_nan=False))
