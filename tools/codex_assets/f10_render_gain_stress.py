"""FE-F10-318. Frozen return gate under a one-frame render-level change."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from f10_history_snapshot import IDS, RATE, REFERENCE, cases, deviation, run
from f10_interval_bound import recovery
from f10_snapshot_gate_bound import ARMS, read


def digest(raw):
    return sha256(raw).hexdigest()


def main(base, probe, pin, channel, dry_run):
    exes = [(p, Path(str(p)+"san")) for p in (base, probe)]
    if [digest(p.read_bytes()) for pair in exes for p in pair] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "60111cf082c9a48a1a83bd99c08b47fd8fbf7c27779b23464599a4d16a145f89",
            "f8abfc3bf2f36ebadb527022c8303c7c3400596b72a8a4e46683344303a63204",
            "4b58384bc5f318c2d6394f1a6542dde89a4faeff8130d19ea64c18639053f67e"]:
        raise ValueError("binary drift")
    old, new = recovery(read(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea")), recovery(read(314, pin))
    raw = REFERENCE.with_name("FE_F10_08.results.json").read_bytes()
    if digest(raw) != "30a56ad8ad10821360919a410bc3ede9a908e1037227c462cbcaac509129060e":
        raise ValueError("input drift")
    pins = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
            for r in json.loads(raw)["stress"]["rows"]}
    rows = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        original = np.column_stack((mic[region, channel].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype("=i2")
        for n in (1, 2, 3):
            key = case["case"], channel, n
            if digest(original.tobytes()) != pins[key]:
                raise ValueError("identity")
            end = 200+n
            data = original.copy()
            data[end, 160:] = np.rint(original[end, 160:].astype(float)*.99)
            buf = data.tobytes()
            row = dict(key=key, digest=digest(buf), changed=int(np.sum(data != original)))
            rows.append(row)
            if dry_run:
                continue
            outputs = []
            for normal, san in exes:
                y = run(normal, buf, n)
                if key[0] == IDS[0] and y.tobytes() != run(san, buf, n).tobytes():
                    raise ValueError("sanitizer")
                outputs.append(y)
            a, b = outputs
            if not np.array_equal(a[[0, 1, 3]], b[[0, 1, 3]]):
                raise ValueError("control")
            for arm, i, first in (("single", 2, end), ("double", 4, 199)):
                if (not np.array_equal(a[i, :first], b[i, :first]) or
                        not np.array_equal(a[i, end+5:end+50], b[i, end+5:end+50])):
                    raise ValueError("prefix or late drift")
                before, after = [deviation(y[0], y[i-1], y[i], slice(end, end+50))["delta_db"]
                                 for y in outputs]
                if not np.isfinite([before, after]).all():
                    raise ValueError("undefined")
                row[arm] = dict(base=before, candidate=after,
                                original_delta=new[key][arm]["total"]["delta_db"] -
                                               old[key][arm]["total"]["delta_db"])
    if len(rows) != 24 or {r["key"] for r in rows} != {k for k in old if k[1] == channel}:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(rows))
    summary = {}
    for arm in ARMS:
        groups = [[r[arm]["candidate"] for r in rows if r["key"][2] == n] for n in (1, 2, 3)]
        values = [r[arm] for r in rows]
        summary[arm] = dict(better=sum(int(v["candidate"] < v["base"]) for v in values),
                            worse=sum(int(v["candidate"] > v["base"]) for v in values),
                            retained=sum(int(v["original_delta"] < 0 and v["candidate"] < v["base"])
                                         for v in values),
                            groups=sum(int(len(g) == 8 and min(g) <= -1 and max(g) <= .3) for g in groups))
    return dict(rows=rows, summary=summary)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "probe"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("channel", type=int, choices=(0, 1))
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(main(**vars(cli.parse_args())), allow_nan=False))
