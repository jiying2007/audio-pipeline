"""FE-F10-358. Exhaustive persistence bound on frozen development histories."""
import argparse
import json

import numpy as np

from f10_release_transfer import labels
from f10_release_history import evidence


def evaluate(pin, dry_run):
    histories = evidence("356.results", pin)["development"]["histories"]
    rows = evidence("357.results", "d25b2993ce8672a4b16c59476204e6c3b2386ef2aa25b1015e5bf677d1e683ed")["development"]["rows"]
    inputs = evidence("243.results", "686976bbb4f966f851b54bf1f021ec8d094711a28250ec6331b559e71ba0bd26")["development"]["rows"]
    original = evidence("127.results", "58749bf875115e5412303a4f3e14a73b89f99af5c673b962977c97e35656851d")["development"]["rows"]
    if len(histories) != 640 or {str(r["index"]) for r in rows} != set(histories):
        raise ValueError("coverage")
    if dry_run:
        return dict(views=len(rows))
    seen, eligible, stats = {}, {}, []
    target = {}
    j = np.arange(330)
    for r in rows:
        i = r["index"]
        bits = np.frombuffer(bytes.fromhex(histories[str(i)]), "u1")
        speech, post = labels(inputs[i]["start"], 1 if i < 136 else original[i-136]["lead"])
        mask, old, new = bits >> 2, (bits & 2) != 0, (bits & 1) != 0
        run = j-np.maximum.accumulate(np.where(new, -1, j))
        count = 0
        for n, age in zip(new, run):
            count = count+1 if n else 0
            if count != age:
                raise ValueError("age")
        active = (mask != 0) & old
        extra = (mask != 0) & new & ~old
        if (active[speech].any() or np.flatnonzero(extra & (run >= 10)).tolist() != r["changed"]
                or bool(active[post[:20]].any()) != r["old"]["hit"]):
            raise ValueError("replay")
        def key(t):
            return int(mask[t]), int(run[t])
        for t in np.flatnonzero(extra & speech).tolist():
            seen.setdefault(key(t), (i, t))
        early = post[:20]
        if not active[early].any():
            eligible[i] = [key(t) for t in early if extra[t]]
        if i == 379:
            target = {int(t): key(t) for t in post if extra[t]}
        stats.append((int(old[speech].any()), int(run[speech].max(initial=0)),
                      int(run[extra & speech].max(initial=0)), int(active[early].any()),
                      int(run[early][extra[early]].max(initial=0))))
    raw, age, unsafe, hit, timely = np.array(stats).T
    sweep = []
    for length in range(1, 332):
        sweep.append(dict(length=length, false=int(np.count_nonzero(raw | (age >= length))),
                          errors=int(np.count_nonzero(unsafe >= length)),
                          hits=int(np.count_nonzero(hit | (timely >= length)))))
    if (sweep[0]["errors"] != 57 or sweep[9]["errors"] != 3 or sweep[9]["false"] != 94
            or sweep[-1]["hits"] != 120 or sweep[-1]["false"] != 49):
        raise ValueError("anchor")
    return dict(sweep=sweep, max_unsafe=int(unsafe.max()), max_added=max(
        (a for keys in eligible.values() for _, a in keys), default=0),
        table_gain=sorted(i for i, keys in eligible.items() if any(k not in seen for k in keys)),
        target={t: dict(key=k, witness=seen.get(k)) for t, k in target.items()})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
