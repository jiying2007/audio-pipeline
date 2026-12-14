"""Frozen development schedules, compare private period repair with ENERGY."""
import hashlib
import json
import sys

import numpy as np

from repeat_gap import IDS, LENGTHS, RATE, REFERENCE, cases, deviation, groups, run


def evaluate(parent, probe, sanitized):
    record = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())
    hashes = {(r["case"], r["channel"], r["frames"]): r["input_sha256"]
              for r in record["stress"]["rows"]}
    baseline = json.loads(REFERENCE.with_name("FE_F10_105.results.json").read_text())
    frozen = {(r["case"], r["channel"], r["frames"]): r
              for r in baseline["development"]["rows"]}
    rows = []
    for exe in (probe, sanitized):
        run(exe, b"", 4, 1)
        run(exe, bytes(255999), 2, 2)
        run(exe, bytes(256001), 2, 2)
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0] - .5) * RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            data = np.column_stack((mic[region, ch].reshape(-1, 160),
                                    ref[region].reshape(-1, 160))).astype(np.int16).tobytes()
            for n in LENGTHS:
                key = (case["case"], ch, n)
                if hashes.pop(key) != hashlib.sha256(data).hexdigest():
                    raise ValueError("input drift")
                expected = frozen.pop(key)
                old, y = run(parent, data, n), run(probe, data, n)
                if not np.array_equal(old[[0, 1, 3]], y[[0, 1, 3]]):
                    raise ValueError("control drift")
                end = 200+n
                if case["case"] == IDS[0] and ch == 0:
                    if not np.array_equal(y, run(sanitized, data, n)):
                        raise ValueError("sanitizer mismatch")
                    x = np.frombuffer(data, np.int16).reshape(400, 320).copy()
                    x[200:end, 160:] = 123
                    x[end+1:] = 0
                    if not np.array_equal(y[2:, :end+1], run(probe, x.tobytes(), n)[2:, :end+1]):
                        raise ValueError("hidden reference or future dependency")
                row = dict(case=key[0], channel=ch, frames=n)
                for label, i, first in (("single", 1, end), ("double", 3, 199)):
                    if not np.array_equal(old[i+1, :first], y[i+1, :first]):
                        raise ValueError("early drift")
                    row[label] = {}
                    for name, a, b in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50)):
                        window = slice(end+a, end+b)
                        if deviation(*old[[0, i, i+1]], window) != expected[label][name]:
                            raise ValueError("ENERGY baseline drift")
                        row[label][name] = deviation(*y[[0, i, i+1]], window)
                    row[label]["change_db"] = (row[label]["total"]["delta_db"] -
                                               expected[label]["total"]["delta_db"])
                rows.append(row)
    if frozen or hashes or len(rows) != 80:
        raise ValueError("coverage")
    summary = {label: groups(rows, label) for label in ("single", "double")}
    met = (all(g["met"] for series in summary.values() for g in series)
           and any(r[k]["change_db"] < 0 for r in rows for k in summary))
    return dict(met=bool(met), groups=summary, rows=rows)


if __name__ == "__main__":
    print(json.dumps(evaluate(*sys.argv[1:]), allow_nan=False))
