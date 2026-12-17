"""Join acoustic and timing outcomes without treating shifted views as independent."""
import argparse
from collections import Counter, defaultdict
import json

from f10_timer_shift import evidence, passed


PINS = {
    "364": "87607c8d1647c0f0271101d43df75a6633d9a8a5061fb3da25facc1124998a28",
    "366": "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8",
    "369": "490342ed9d2a18f7a1cd62f6649658dc338754af0fe08bc682afeb82f0d412de",
    "373": "c973aaf1ce1a8d164a22c30e4b155f7b00872440d8c5cd546f25d8724c13c0d9",
    "379": "69e1afd877f7c10626e608a2931228f3538178e4b78bd5760f59e071fc1060ac"
}


def values(score):
    return [score["delta"], *score["gap"], *score["end"]]


def evaluate(edge, held, dry_run):
    def rows(n):
        pin = {414: edge, 416: held}.get(n) or PINS[str(n)]
        return evidence(f"{n}.results", pin)["development"]["rows"]

    def key(r):
        return r["index"], r.get("offset", 0)

    anchors = {key(r): r["new"]["score"] for n in (364, 366, 369)
               for r in rows(n) if n == 364 or r["offset"]}
    initial = {key(r): r.get("score", anchors[key(r)]) for r in rows(373)}
    fresh = {key(r): r["old"]["score"] for r in rows(379)}
    if len(initial) != 800 or len(fresh) != 128 or initial.keys() & fresh.keys():
        raise ValueError("cohort")
    initial.update(fresh)
    seen = set()
    counts = defaultdict(Counter)
    patterns = defaultdict(Counter)
    names = ["delta", "pre_mid", "pre_high", "post_mid", "post_high"]
    edges, holds = rows(414), rows(416)
    if len(edges) != len(holds):
        raise ValueError("length drift")
    for a, b in zip(edges, holds):
        idx = a["i"], a["off"]
        if (idx in seen or idx != (b["i"], b["off"]) or a["k"] != b["k"]
                or a["new"] != b["old"] or b["old"][:4] != b["new"][:4]):
            raise ValueError("view drift")
        seen.add(idx)
        base = initial[idx]
        before = a.get("score", base)
        after = b.get("score", before)
        if b.get("prior", before) != before:
            raise ValueError("prior drift")
        cohort = "shift" if idx in fresh else "known"
        for stage, flags, score in [(373, a["old"], base), (414, a["new"], before),
                                    (416, b["new"], after)]:
            raw, action, request, timely, acoustic = flags
            metrics = passed(score)
            if len(metrics) != 5 or all(metrics) != acoustic:
                raise ValueError("acoustic drift")
            timing = not raw and not action and request and timely
            missing = [name for name, ok in zip(names, metrics) if not ok]
            for group in ("total", cohort, f"{cohort}_{a['k']}"):
                label = f"{stage}_{group}"
                c = counts[label]
                c.update(n=1, acoustic=int(acoustic), timing=int(timing),
                         joint=int(timing and acoustic), timely_acoustic=int(timely and acoustic),
                         post_ceiling=int(timing and all(metrics[:3])))
                c.update(missing)
                patterns[label]["+".join(missing) or "pass"] += 1
                if stage == 416:
                    for name, x, y in zip(names, values(before), values(after)):
                        c["drop_"+name] += int(y < x)
    if seen != initial.keys():
        raise ValueError("missing views")
    return dict(n=len(seen)) if dry_run else dict(counts=counts, patterns=patterns)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edge")
    parser.add_argument("held")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), sort_keys=True))
