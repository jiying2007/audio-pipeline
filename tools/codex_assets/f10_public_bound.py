"""FE-F10-188. Evaluate fixed power-cap certificates on historical weak speech."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_public_jump import evaluate, evidence, measure, recordings, replay
from f10_voice_certificate import certificate, check


def audit(args):
    check()
    evaluate(*args, dry_run=True)
    old = evidence("53.results", "8688c5b69714d82035ac6119cb9f2e8a41ca6db206990b01b649de47af1215c5")
    locked = evidence("162.results", "1c2569f0c236c0f2c01a70419d516027029486058ebf887b81704672c6722a40")["evaluation"]["rows"]
    if len(locked) != 352:
        raise ValueError("coverage")
    data = recordings(*args[3:])
    for i, r in enumerate(old["evaluation"]["rows"]):
        if r["peak"] != 750:
            continue
        x = np.pad(np.rint(750*data[r["corpus"], r["clip"]]), (32000, 0))
        for jump in (False, True):
            key = r["backend"], r["profile"], jump
            row = locked[2*i+int(jump)]
            normal, _, out, restored = replay(args[:3], key, x)
            if row["jump"] != jump or restored != row["restored"]:
                raise ValueError("trace drift")
            a, b = [measure(y, x, 0, 1) for y in (normal, out)]
            valid = None not in row["values"]
            for w, offset in (("onset", 0), ("late", 4)):
                pair = ([b[w][k]-a[w][k] for k in ("relative_error", "projection")]
                        if "relative_error" in a[w] else [None, None])
                if pair != row["values"][offset:offset+2]:
                    raise ValueError("score drift")
            delta = row["values"][5]
            proof = None
            if delta is not None:
                proof = certificate(x[48000:63840].reshape(99, 160), normal.reshape(-1, 160)[301:])
                if delta > proof["upper"]:
                    raise ValueError("invalid bound")
            yield dict(index=i, jump=jump, valid=valid, delta=delta, proof=proof)


def summarize(rows, jump):
    group = [r for r in rows if r["jump"] == jump]
    valid = [r for r in group if r["valid"]]
    missed = [r for r in valid if r["delta"] < .03]
    if len(group) != 88 or len(valid) != 80 or (jump and len(missed) != 75):
        raise ValueError("population drift")
    return dict(valid=len(valid), undefined=len(group)-len(valid), below=len(missed),
                excluded=sum(r["proof"]["excluded"] for r in missed))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("paths", type=Path, nargs=6, help="fallback parent root ami p808 arrays")
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    if args.dry_run:
        check()
        result = evaluate(*args.paths, dry_run=True)
    else:
        rows = list(audit(args.paths))
        jump = summarize(rows, True)
        result = dict(met=2*jump["excluded"] >= jump["below"], jump=jump,
                      steady=summarize(rows, False), rows=rows)
    print(json.dumps(result, allow_nan=False))
