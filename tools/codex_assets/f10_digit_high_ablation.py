"""F10-466 ablation. Keep the frozen 449 control and remove high-bin correction."""
import argparse
import json
from pathlib import Path

from f10_digit_spatial_gain import evaluate, evidence, summary


def ablate(args):
    if (args.reference, args.parent) != ("3a106c5edabc4e2d065148eb0c037d76e6b783b726bc9935575c805a9bc1a2b6",
                                         "5e8c7fec699a06656fb5470da375f557a8dbed1bc601519ab6f5a3666abfb172"):
        raise ValueError("evidence identity")
    prior = evidence("465.results", "3e4163c7ac611df17a03768c168fa81029b3bed330f7158c2614d26558f7f4ce")["development"]["rows"]
    result = evaluate(**vars(args), pins=["5bfe4e0110bf3cb031249d18ad7984329e32cb808f2622cc4cf843dfe1bdb159",
                                         "dddecd07977f8ccd015bbc9f7c493b41017953b5c2ca193c2c2b5af4edef67e4"])
    if args.dry_run:
        return result
    rows = result["rows"]
    if len(rows) != 160 or len(prior) != 160:
        raise ValueError("coverage")
    for old, row in zip(prior, rows):
        if any(row[k] != old[k] for k in ("index", "peak", "fold", "k", "active", "timely")):
            raise ValueError("view drift")
        arm = row["paired"]
        if arm["stats"][:4] != old["stats"][:4] or any(arm[k] != old[k] for k in ("active", "timely")):
            raise ValueError("timing drift")
        for key in ("metrics", "stats", "active", "timely"):
            row[key] = old[key]
    return dict(rows=rows, overall=summary(rows),
                weak=summary([r for r in rows if r["peak"] == 750]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference")
    cli.add_argument("parent")
    for name in ("probe", "coherence", "archive", "timer", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(ablate(cli.parse_args()), allow_nan=False))
