"""Pair a pinned mid-band probe with 449 on the frozen four development folds."""
import argparse
import json
from pathlib import Path

from f10_digit_spatial_gain import evaluate, evidence, summary


def paired(args):
    original = evidence("449.results", "19849c4ab4b75d33d34b0fd1fc6f0006eaea58a9b2225dee23aee38099ff1565")["development"]["rows"]
    matched = evidence("465.results", "3e4163c7ac611df17a03768c168fa81029b3bed330f7158c2614d26558f7f4ce")["development"]["rows"]
    if len(original) != 160 or len(matched) != 160:
        raise ValueError("control coverage")
    result = evaluate(**vars(args))
    if args.dry_run:
        return result
    rows = result["rows"]
    if len(rows) != len(original):
        raise ValueError("candidate coverage")
    for old, prior, row in zip(original, matched, rows):
        if any(old[k] != prior[k] or old[k] != row[k] for k in ("index", "peak", "fold", "k")):
            raise ValueError("view drift")
        if any(old[k] != row[k] for k in ("metrics", "stats", "active", "timely")):
            raise ValueError("425 replay drift")
        before, after = old["paired"], row["paired"]
        if any(before[k] != prior[k] for k in before):
            raise ValueError("449 control drift")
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
    cli.add_argument("pins", nargs=2, metavar="SHA256")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(paired(cli.parse_args()), allow_nan=False))
