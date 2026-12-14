"""Offline lower bounds on single-gap recovery error under restricted edits."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_gap_origin import inputs, run, deviation, digest, read


def minimum_count(errors, limit):
    count = int(np.searchsorted(np.cumsum(errors), errors.sum()-limit)) + 1
    if not errors[count:].sum() <= limit < errors[count-1:].sum():
        raise ValueError("minimum not certified")
    return count


def evaluate(base, candidate, pin, dry_run):
    if pin != "b36ff8802caf5937e654899b68b0fd73e5db9a133af85cbe12d7f88b09f72e5e":
        raise ValueError("evidence identity")
    san = Path(str(candidate)+"san")
    if [digest(p.read_bytes()) for p in (base, candidate, san)] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "51847b014a82b003b1f142a9502479cd26f93eb8dac2ce10a5a5555778e51a74",
            "63871cd616ddacfb61736320a5313a842d69fcc2445a11e30ab5188c92f15569"]:
        raise ValueError("program identity")
    failures = [r for r in read(460, pin)["rows"] if r["single"]["total"]["delta_db"] > .3]
    jobs = {(case, ch, shift, n): data for case, ch, shift, n, data in inputs()}
    if len(failures) != 4 or len(jobs) != 160:
        raise ValueError("coverage")
    rows = []
    mask = np.r_[448:462, 466:484, 512:518]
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
        sl = slice(200+n, 250+n)
        for y, label in ((a, "base_single"), (b, "single")):
            if deviation(y[0], y[1], y[2], sl) != r[label]["total"]:
                raise ValueError("score drift")
        expected = a[:3].copy()
        idx = (200+n)*160+mask
        expected[2].reshape(-1)[idx] = b[2].reshape(-1)[idx]
        if expected.tobytes() != b[:3].tobytes():
            raise ValueError("unbounded edit")
        err = ((a[2, sl]-a[0, sl])**2).ravel()
        zero = ((a[1, sl]-a[0, sl])**2).sum()
        limit = 10**.03*zero
        rows.append(dict(key=key, baseline_db=r["base_single"]["total"]["delta_db"],
                         mask_db=10*np.log10(np.delete(err, mask).sum()/zero),
                         first_800_db=10*np.log10(err[800:].sum()/zero),
                         full_residual=float(err[8000:].sum()),
                         min_prefix=minimum_count(err, limit),
                         min_points=minimum_count(np.sort(err)[::-1], limit)))
    return dict(failures=len(failures), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
