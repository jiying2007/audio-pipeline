"""Single weight intervention after five valid recovery hops."""
import argparse
import json
from pathlib import Path

from f10_gap_origin import inputs, run, deviation, digest, read


def evaluate(base, candidate, pin, dry_run):
    if pin != "b36ff8802caf5937e654899b68b0fd73e5db9a133af85cbe12d7f88b09f72e5e":
        raise ValueError("evidence identity")
    san = Path(str(candidate)+"san")
    if [digest(p.read_bytes()) for p in (base, candidate, san)] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "3da0860b73ddcde549fd30437f05b81ec81b08b3277b79eb8bd99c603ff2b067",
            "165d04e35c24a84750840e8e639ebc23e9f0726820fb38c8895433ef2e6ee2f2"]:
        raise ValueError("program identity")
    failures = [r for r in read(460, pin)["rows"] if r["single"]["total"]["delta_db"] > .3]
    jobs = {(case, ch, shift, n): data for case, ch, shift, n, data in inputs()}
    if len(failures) != 4 or len(jobs) != 160:
        raise ValueError("coverage")
    rows = []
    for r in failures:
        key = tuple(r[k] for k in ("case", "channel", "shift", "frames"))
        buf = jobs[key].tobytes()
        n = key[-1]
        if digest(buf) != r["sha256"] or n != 3:
            raise ValueError("view identity")
        if dry_run:
            continue
        a, b, check = (run(exe, buf, n) for exe in (base, candidate, san))
        if b.tobytes() != check.tobytes():
            raise ValueError("sanitizer drift")
        expected = a.copy()
        expected[2, 205+n:] = b[2, 205+n:]
        if expected.tobytes() != b.tobytes():
            raise ValueError("control drift")
        row = dict(key=key, matches_zero=b[2, 205+n:].tobytes() == b[1, 205+n:].tobytes())
        for label, y in (("base", a), ("swap", b)):
            row[label] = {name: deviation(y[0], y[1], y[2], slice(200+n+lo, 200+n+hi))
                          for name, lo, hi in (("early", 0, 5), ("late", 5, 50), ("total", 0, 50))}
        if row["base"] != r["base_single"]:
            raise ValueError("base drift")
        rows.append(row)
    return dict(rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
