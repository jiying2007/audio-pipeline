"""Common interval support with exact independent suffix lower bounds."""
import argparse
from itertools import accumulate, combinations
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_gap_block_write import costs, exact_squares, observations, verify
from f10_grid_exactness import inputs
from f10_window_grid import deviation, digest, read


def solve(constraints, segments, budget=3000000):
    # Each consecutive pair contributes -prefix[start] + prefix[stop].
    n = len(constraints[0][0])
    length = 2*segments
    tables = []
    for prefix, cap in constraints:
        dp = [[0]*(n+1) for _ in range(length+1)]
        for j in reversed(range(length)):
            last = n-length+j
            for i in range(last, -1, -1):
                cost = (prefix[i] if j % 2 else -prefix[i])+dp[j+1][i+1]
                dp[j][i] = cost if i == last else min(cost, dp[j][i+1])
        tables.append((prefix, cap, dp))
    nodes = 0

    def visit(path, lo, caps):
        nonlocal nodes
        j = len(path)
        if j == length:
            return path
        for i in range(lo, n-length+j+1):
            if nodes >= budget:
                raise StopIteration
            nodes += 1
            remaining = []
            for cap, (p, _, dp) in zip(caps, tables):
                if dp[j][i] > cap:
                    return None
                rest = cap-p[i] if j % 2 else cap+p[i]
                if dp[j+1][i+1] > rest:
                    break
                remaining.append(rest)
            else:
                found = visit(path+(i,), i+1, remaining)
                if found is not None:
                    return found
        return None

    try:
        answer = visit((), 0, [cap for _, cap, _ in tables])
    except StopIteration:
        return dict(nodes=nodes, status="undecided", answer=None)
    return dict(nodes=nodes, status="found" if answer else "infeasible", answer=answer)


def self_test():
    for seed in range(12):
        tests = [([(i*i+seed*i+j*3*i) % 11 for i in range(12)], j-3) for j in range(4)]
        for k in range(1, 6):
            expect = next((q for q in combinations(range(12), 2*k)
                           if all(sum(p[b]-p[a] for a, b in zip(q[::2], q[1::2])) <= cap
                                  for p, cap in tests)), None)
            if solve(tests, k)["answer"] != expect:
                raise ValueError("suffix bound")
    if solve([([0, 0, 0], 0)], 1, 1)["status"] != "undecided":
        raise ValueError("budget")


def evaluate(base, candidate, window, pin, dry_run):
    if digest(window.read_bytes()) != "0415b3614cc6ff9e6b1e7791c9014de4651aef807e50e158b44538252f0a6f1a":
        raise ValueError("window program")
    jobs = [j for j in observations(base, candidate, pin, dry_run) if j[0]["branch"] == "single"]
    if dry_run:
        return dict(targets=8, controls=2)
    history = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    constraints, limits, deltas = [], [], []
    for job, (row, data, _, _) in zip(jobs, inputs([j[0] for j in jobs])):
        _, target, zero, baseline, out, *_ = job
        n = row["key"][2]
        result = subprocess.run([window, str(n)], input=data, capture_output=True, check=True, timeout=15)
        old = np.frombuffer(result.stdout, "=f4").reshape(5, 400, 160).astype(float)[:, 200+n:250+n]
        anchor, = [r["single"] for r in history[str(row["percent"])]["rows"] if r["key"] == row["key"]]
        score = deviation(target, zero, old[2], slice(None))["delta_db"]
        if (result.stderr or not np.array_equal(old[:2], [target, zero]) or score != anchor["candidate"]):
            raise ValueError("historical replay")
        deltas.append(score-anchor["base"])
        rec, weak, _ = costs(job)
        constraints.extend([(rec[448:640], -int(row["target"])), (weak[448:640], 0)])
        a, b, t, h = exact_squares(baseline, out, target, old[2])
        diff = [(y-z)**2-(x-z)**2 for x, y, z in zip(a, b, t)]
        limit = sum((y-z)**2-(x-z)**2 for x, y, z in zip(a, h, t))
        limits.append((list(accumulate(diff[448:640], initial=0)), limit))
    if len(limits) != 10:
        raise ValueError("coverage")

    def validate(parts):
        mask = np.zeros(800, dtype=bool)
        for a, b in parts:
            mask[448+a:448+b] = True
        rows = []
        for job, delta in zip(jobs, deltas):
            row = verify(job, mask.reshape(5, 160))
            row["vs342"] = row["recovery"]-delta
            rows.append(row)
        return dict(intervals=[(a+448, b+448) for a, b in parts], rows=rows)

    self_test()
    checks = [(list(accumulate(v, initial=0)), cap) for v, cap in constraints] + limits
    runs = {}
    for k in range(1, 6):
        result = solve(checks, k)
        runs[str(k)] = result
        if k < 3 and result["status"] != "infeasible":
            raise ValueError("403 control")
        if result["answer"]:
            path = result["answer"]
            parts = tuple(zip(path[::2], path[1::2]))
            if any(sum(p[b]-p[a] for a, b in parts) > cap for p, cap in checks):
                raise ValueError("invalid witness")
            candidate = validate(parts)
            candidate["met"] = all(r["safe"] and r["vs342"] <= 0 for r in candidate["rows"])
            return dict(runs=runs, selection=candidate)
    return dict(runs=runs, selection=None)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate", "window"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))
