"""FE-F10-142. Continuous scalar-gain bounds on aligned erased output frames."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_gap_voice import assess, evidence, measure, packed, run, signals


def controls(root, san):
    assess(root, san, True)
    old = evidence("138.results", "89742b3622a6bd8bf5a20a6169f3cb595b3b0ae9ed04f34de00294baa37f3a68")["development"]
    if not old["met"] or len(old["rows"]) != 24:
        raise ValueError("baseline coverage")
    return old["rows"]


def replay(root, san, r, scene):
    name = r["backend"].lower()+("san" if san else "")
    mic, ref, x = signals(scene)
    ref[32000:32000+160*r["frames"]] = 0
    data = packed(mic, ref)
    y = run(root/name/"f10_stream", r["profile"], data)
    if (hashlib.sha256(data).hexdigest() != r[scene]["input_sha256"] or
            hashlib.sha256(y.tobytes()).hexdigest() != r[scene]["output_sha256"]):
        raise ValueError("control drift")
    out = y["audio"][:, 3].astype(float)
    if measure(out, x, 0, 1) != r[scene]["candidate"]:
        raise ValueError("score drift")
    return out, x, y["audio"][:, 0].astype(float)


def bounds(e, y, x, length):
    # For g < 1, weak error cannot increase iff (1+g) YY >= 2 YX.
    a, b = y[:length], x[:length]
    yy, yx = a@a, a@b
    lower = max(0., min(1., 2*yx/yy-1)) if yy else 0.
    total = e@e
    if total <= 0 or x@x <= 0:
        raise ValueError("undefined power ratio")
    share = (e[:length]@e[:length])/total
    saving = 1-10**(-.1)
    upper = float(np.sqrt(1-saving/share)) if share >= saving else None
    for g in (0., .5, 1., lower, upper):
        if g is None:
            continue
        weak, echo = y.copy(), e.copy()
        weak[:length] *= g
        echo[:length] *= g
        delta = (np.sum((weak-x)**2)-np.sum((y-x)**2))/(x@x)
        predicted = (g-1)*((g+1)*yy-2*yx)/(x@x)
        if (abs(predicted-delta) > 1e-10 or
                abs(echo@echo/total-(1+(g*g-1)*share)) > 1e-10):
            raise ValueError("quadratic mismatch")
    return dict(lower=lower, upper=upper, echo_share=share,
                feasible=bool(upper is not None and lower <= upper))


def evaluate(root, san, dry):
    baseline = controls(root, san)
    v = np.ones(10)
    if (bounds(v, v, v, 10)["feasible"] or not bounds(v, 2*v, v, 10)["feasible"]
            or bounds(v, 2*v, v, 1)["upper"] is not None):
        raise ValueError("boundary")
    if dry:
        return dict(views=len(baseline)*2)
    rows = []
    for r in baseline:
        echo, _, _ = replay(root, san, r, "echo")
        weak, x, _ = replay(root, san, r, "weak")
        n = r["frames"]
        if n:
            values = bounds(echo[201:211].ravel(), weak[201:211].ravel(),
                            x[32000:33600]/32768, 160*min(n, 10))
            rows.append(dict(backend=r["backend"], profile=r["profile"], frames=n, **values))
    if len(rows) != 20:
        raise ValueError("coverage")
    lower = max(r["lower"] for r in rows)
    upper = max((r["upper"] for r in rows if r["upper"] is not None), default=None)
    return dict(met=bool(upper is not None and lower <= upper), lower=lower, upper=upper, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--san", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.root, args.san, args.dry_run), allow_nan=False))
