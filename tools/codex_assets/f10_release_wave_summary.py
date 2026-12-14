"""Audit FE-F10-354 paired waveform counts against frozen release decisions."""
import argparse
import json
import math
from pathlib import Path

from f10_mask_coverage import evidence, passed


def group(rows, arm):
    def result(r):
        return r["base"] if arm == "base" else r[arm]["score"]
    flags = [passed(result(r)) for r in rows]
    if any(not math.isfinite(v) for r in rows for v in
           [result(r)["delta"], *result(r)["end"], *result(r)["gap"]]):
        raise ValueError("nonfinite metric")
    stats = dict(n=len(rows), passes=[sum(col) for col in zip(*flags)],
                 complete=sum(map(all, flags)))
    if arm != "base":
        if any(r[arm]["all_pass"] != all(ok) for r, ok in zip(rows, flags)):
            raise ValueError("threshold drift")
        stats.update(requested=sum(r[arm]["timely"] for r in rows),
                     hit=sum(r[arm]["hit"] for r in rows),
                     false=sum(r[arm]["false"] for r in rows),
                     error=sum(r[arm]["error"] > 0 for r in rows))
    return stats


def compare(rows):
    def changes(k):
        return [sum(passed(r["old"]["score"])[k] == old and
                    passed(r["new"]["score"])[k] != old for r in rows)
                for old in (False, True)]
    added = [r for r in rows if r["new"]["timely"] and not r["old"]["timely"]]
    return dict(base=group(rows, "base"), old=group(rows, "old"), new=group(rows, "new"),
                speech_gain_loss=changes(0), end_mid_gain_loss=changes(3),
                new_requests=group(added, "new"),
                new_request_end_gain=sum(r["new"]["score"]["end"][0] > r["old"]["score"]["end"][0]
                                         for r in added),
                new_request_cross=sum(r["new"]["score"]["end"][0] >= 3 > r["old"]["score"]["end"][0]
                                      for r in added),
                lost_requests=sum(r["old"]["timely"] and not r["new"]["timely"] for r in rows),
                additional_speech_failures=sum(r["base"]["delta"] >= -.3 > r["new"]["score"]["delta"]
                                               for r in rows))


def summarize(rows):
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    expected = {}
    for i, r in enumerate(inputs):
        expected.setdefault(r["sha256"], i)
    if len(rows) != 640 or sorted(r["index"] for r in rows) != sorted(expected.values()):
        raise ValueError("coverage")
    lookup = {inputs[r["index"]]["sha256"]: r for r in rows}
    if any(inputs[r["index"]]["case"] != r["background"] for r in rows):
        raise ValueError("background")
    stats = {k: compare([r for r in rows if r["background"] == k]) for k in (5, 13)}
    for arm, n, pin in (("old", 319, "eb42dd7d28907236aae4cccc5e6a719b0df4271f5e9d436ea9abd4b28ad1753d"),
                        ("new", 328, "acc62ff7a5d97e294dbfc70479dbcfd9d3956aa5ed2bbc30fc9b8ef7c9a14605")):
        prior = evidence(str(n)+".results", pin)["development"]
        for f in prior["folds"]:
            s = stats[f["test"]][arm]
            if (s["n"], s["false"], s["n"]-s["requested"]) != (f["views"], f["false_views"], f["misses"]):
                raise ValueError("decision drift")
        hard = [lookup[inputs[h["index"]]["sha256"]] for h in prior["hard"]]
        if len(hard) != 21 or any(
                (r[arm]["error"], r[arm]["hit"]) != (h["errors"], bool(h["hits"] and h["hits"][0] < 20))
                for r, h in zip(hard, prior["hard"])):
            raise ValueError("hard decision drift")
    return dict(backgrounds=stats, hard=compare(hard), unique_hard=len({r["index"] for r in hard}))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("result", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    report = summarize(json.loads(args.result.read_bytes())["development"]["rows"])
    print(json.dumps({"checked": True} if args.dry_run else report, allow_nan=False))
