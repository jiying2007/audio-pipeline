"""F10-465: compare midband difference attenuation to the frozen 449 arm."""
import argparse
import json
from pathlib import Path

from f10_digit_spatial_gain import evaluate, evidence, summary


def compare(reference, parent, probe, coherence, archive, timer, candidate, dry_run):
    if (reference, parent) != ("3a106c5edabc4e2d065148eb0c037d76e6b783b726bc9935575c805a9bc1a2b6",
                                "5e8c7fec699a06656fb5470da375f557a8dbed1bc601519ab6f5a3666abfb172"):
        raise ValueError("evidence identity")
    original = evidence("449.results", "19849c4ab4b75d33d34b0fd1fc6f0006eaea58a9b2225dee23aee38099ff1565")["development"]["rows"]
    trace = evidence("464.results", "16ad8ccaf7ac676fe0e3624887c3ab1d058d94067c39a4dcd496e948ecc7f253")["development"]["rows"]
    if len(original) != 160 or len(trace) != 160:
        raise ValueError("coverage")
    pins = ["44afaddad27bb040d81e700be3b2d11c5eabea1483a5b2e8d0599355ecd903f7",
            "d14991c892ff62785a0728c0325aa2d8c7903d50dfdb541f2e618dcac56e2167"]
    result = evaluate(reference, parent, probe, coherence, archive, timer, candidate, dry_run, pins)
    if dry_run:
        return result
    rows = result["rows"]
    if len(rows) != 160:
        raise ValueError("missing views")
    for old, check, row in zip(original, trace, rows):
        for key in ("index", "peak", "fold", "k"):
            if old[key] != row[key] or old[key] != check[key]:
                raise ValueError("view identity")
        before, after = old["paired"], row["paired"]
        if before["metrics"] != check["metrics"]:
            raise ValueError("trace drift")
        if (before["stats"][:4] != after["stats"][:4] or
                any(before[k] != after[k] for k in ("active", "timely"))):
            raise ValueError("timing drift")
        row.update(before)
    return dict(rows=rows, overall=summary(rows),
                weak=summary([r for r in rows if r["peak"] == 750]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("probe", "coherence", "archive", "timer", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(compare(**vars(cli.parse_args())), allow_nan=False))
