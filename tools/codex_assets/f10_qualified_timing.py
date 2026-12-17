"""Attribute timing failures among acoustically qualified development views."""
import argparse
from collections import Counter, defaultdict
import json
import zlib

import numpy as np

from f10_release_transfer import labels
from f10_timer_shift import evidence
from f10_trigger_interval import interval


def evaluate(edge, held, joint, dry_run):
    def read(batch, pin):
        return evidence(f"{batch}.results", pin)["development"]

    traces = read(374, "498b891930c22939a0d194aa9ae74490ed4b908303d4403fd8c3a5efafa15fd1")["rows"]
    edges = read(414, edge)["rows"]
    holds = read(416, held)["rows"]
    expected = read(417, joint)["counts"]["416_total"]
    if (len(traces), len(edges), len(holds)) != (800, 928, 928):
        raise ValueError("length")
    failures = []
    counts = defaultdict(Counter)
    seen = set()
    qualified = 0
    for j, (a, b) in enumerate(zip(edges, holds)):
        key = b["i"], b["off"], b["k"]
        if key in seen or key != (a["i"], a["off"], a["k"]) or a["new"] != b["old"]:
            raise ValueError("identity")
        seen.add(key)
        raw, error, request, timely, acoustic = b["new"]
        if error or (timely and not request):
            raise ValueError("unexpected timing")
        if j < len(traces):
            r = traces[j]
            if key != (r["i"], r["offset"], r["k"]):
                raise ValueError("trace identity")
            bits = np.frombuffer(zlib.decompress(bytes.fromhex(r["trace"])), "u1")
            speech, post = labels(r["start"], r["lead"])
            early, late = post[:20], post[20:40]
            mask = bits >> 2
            x, y = (bits & 2) != 0, (bits & 1) != 0
            active = interval(mask, x & y, y, 18) | (x & (mask > 0))
            for stage in (a, b):
                active[stage["changed"]] ^= True
                if (active[speech].any() != stage["new"][1] or
                        active[early].any() != stage["new"][3] or
                        (active & (mask == 0)).any()):
                    raise ValueError("action drift")
            if (x | y)[early].any() != a["old"][2] or (x | y)[speech].any() != a["old"][0]:
                raise ValueError("base request drift")
        if not acoustic:
            continue
        qualified += 1
        if not raw and timely:
            continue
        reason = "timely" if timely else "blocked" if request else "absent"
        group = "known" if j < len(traces) else "shift"
        item = dict(key=key, raw=raw, reason=reason, group=group)
        if group == "known":
            item.update(open=int((mask[early] > 0).sum()),
                        late_original=int((x | y)[late].sum()),
                        late_active=int(active[late].sum()))
        failures.append(item)
        for category in ("all", group, f"{group}_{key[2]}"):
            c = counts[category]
            c[reason] += 1
            c["raw_"+reason] += int(raw)
            if group == "known" and not timely:
                c[reason+"_closed"] += int(not item["open"])
                c[reason+"_late_original"] += int(item["late_original"] > 0)
                c[reason+"_late_active"] += int(item["late_active"] > 0)
    if qualified != expected["acoustic"] or qualified-len(failures) != expected["joint"]:
        raise ValueError("joint drift")
    return dict(n=len(seen)) if dry_run else dict(counts=counts, failures=failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edge")
    parser.add_argument("held")
    parser.add_argument("joint")
    parser.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(parser.parse_args())), sort_keys=True))
