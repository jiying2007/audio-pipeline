"""Frozen five-hop shadow decision with paired speech crossing the handoff."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from f10_gap_origin import inputs, run, deviation, digest, read, groups, REFERENCE, IDS
from f10_project_weak import signals, paired


def evaluate(base, candidate, pin, dry_run):
    if pin != "e0fa99751b366c3056800aa31123af2719085a7e53ad889f4d50d1827fd9fd7f":
        raise ValueError("evidence identity")
    read(462, pin)
    san = Path(str(candidate)+"san")
    if [digest(p.read_bytes()) for p in (base, candidate, san)] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "13f494269eb81c64f53fa6d821aaf04ce464020ef9302af548905464747d9272",
            "074683a308bbd4d93b929ce7368a1b55a97ed73b35144b6c807361dc05a580ef"]:
        raise ValueError("program identity")
    jobs = {(k, ch, shift, n): d for k, ch, shift, n, d in inputs()}
    original = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_bytes())
    for r in original["stress"]["rows"]:
        k, ch, n = r["case"], r["channel"], r["frames"]
        center = np.vstack((jobs[k, ch, -1, n][1:], jobs[k, ch, 1, n][-2:-1]))
        if digest(center.tobytes()) != r["input_sha256"]:
            raise ValueError("center identity")
        jobs[k, ch, 0, n] = center
    if len(jobs) != 240:
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(jobs))
    weak = signals("weak")[2][32000:32800].reshape(5, 160).astype(float)
    if np.max(np.abs(weak)) > 750 or not np.any(weak):
        raise ValueError("weak level")

    def trial(item):
        (k, ch, shift, n), data = item
        end = 200+n
        cut = end+5
        audit = k == IDS[0] and ch == 0 and n == 3

        def render(buf):
            a, b = (run(exe, buf, n) for exe in (base, candidate))
            secondary, primary = [sum(x*x for x in frame) for frame in a[1:3, cut-1]]
            swap = bool(secondary < primary)
            expected = a.copy()
            if swap:
                expected[2, cut:] = a[1, cut:]
            if b.tobytes() != expected.tobytes():
                raise ValueError("independent shadow mismatch")
            if audit and run(san, buf, n).tobytes() != b.tobytes():
                raise ValueError("sanitizer mismatch")
            return a, b, swap

        a, b, swap = render(data.tobytes())
        if audit:
            hidden = data.copy()
            hidden[200:end, 160:] = 123
            hidden[cut+1:] = 0
            altered = run(candidate, hidden.tobytes(), n)
            if not np.array_equal(b[2, :cut+1], altered[2, :cut+1]):
                raise ValueError("causality")
        row = dict(case=k, channel=ch, shift=shift, frames=n, swap=swap, sha256=digest(data.tobytes()))
        for label, arm, y in (("base", 2, a), ("single", 2, b), ("double", 4, b)):
            row[label] = dict(total=deviation(y[0], y[arm-1], y[arm], slice(end, end+50)))
        if shift == 0 and n <= 3:
            w = slice(cut-1, cut+4)
            mix = data.astype(float)
            mix[w, :160] += weak
            if not np.array_equal(mix, mix.astype("=i2")):
                raise ValueError("range")
            buf = mix.astype("=i2").tobytes()
            u, v, changed = render(buf)
            if not np.array_equal(v[:, :cut-1], b[:, :cut-1]):
                raise ValueError("injection prefix")
            row["weak"] = dict(base=paired(u[2, w]-a[2, w], weak/32768),
                               test=paired(v[2, w]-b[2, w], weak/32768),
                               swap=changed, sha256=digest(buf))
        return row

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, jobs.items()))
    summary = []
    for shift in (-1, 0, 1):
        block = [r for r in rows if r["shift"] == shift]
        summary.append(dict(shift=shift, **{key: groups(block, key) for key in ("base", "single", "double")}))
    if sum("weak" in r for r in rows) != 48:
        raise ValueError("weak coverage")
    return dict(rows=rows, summary=summary)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
