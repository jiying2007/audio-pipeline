"""FE-F10-178. Compare the paired concentration candidate against FE-F10-164 scores."""
import argparse
from pathlib import Path
import json
import runpy

from f10_motion_retest import check, evidence, phase_scores, report, scores


def evaluate(base, control, anchor, candidate, phase, san, dry_run):
    previous = evidence("126.results", "e7ef76c4eb4a7ac28607d1d98ba0a0850fa437c2acdd989b7ec395df7ec940ea")
    timing = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")
    locked = evidence("177.results", "6a3b8f9bae24ec7840bf80b5cab4409aeccd2946f544b7e0d98e7792c56e40e3")
    reference = evidence("164.results", "e6f9afeae142af175a48921489975d28c282358067192122983f485ae2dbfe45")
    for record, exe in ((timing, anchor), (locked, candidate)):
        hashes = {Path(p).name: h for h, p in (s.split() for s in record["binary_sha256"].splitlines())}
        for path in (exe, Path(str(exe)+"san")):
            if path.name not in hashes:
                raise ValueError("unexpected binary: "+path.name)
            check(path, hashes[path.name])
    check(control, "64a8d14cad2d7cc83c09cec74bcb7d3674772981659a48bc163a95fd823dbfd5")
    check(base/"phase.py", "fda0dcedcae3ab456d4a87f3eb89cf4cb5ea7dde88b0de90c1e32a8b25926c8f")
    check(base/"retest.py", "1882d473582cee930170aca9521335958c1d9877a854ce366d7fb08d23ab0db7")
    if dry_run:
        return dict(views=136 if phase else 460)
    if phase:
        if san:
            raise ValueError("phase always checks both builds")
        result = runpy.run_path(str(base/"phase.py"))["assess"](
            [anchor, Path(str(anchor)+"san"), candidate, Path(str(candidate)+"san")])
        if [r["sha256"] for r in result["rows"]] != [r["sha256"] for r in previous["timing"]["rows"]]:
            raise ValueError("phase inputs")
        return report(reference["phase"]["scores"], phase_scores(result))
    result = runpy.run_path(str(base/"retest.py"))["run"](
        control, Path(str(candidate)+"san") if san else candidate)
    baseline = previous["development"]
    if [v["restored"] for v in result["records"]] != [v["restored"] for v in baseline["records"]]:
        raise ValueError("decision drift")
    return dict(report(reference["development"]["scores"], scores(result)), outputs=[v["output"] for v in result["records"]])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "control", "anchor", "candidate"):
        cli.add_argument(name, type=Path)
    for name in ("--phase", "--san", "--dry-run"):
        cli.add_argument(name, action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
