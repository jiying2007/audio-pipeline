#!/usr/bin/env python3
"""Fail-closed guard for ADR-0001 (research freeze, 2026-12-17).

Rejects pull requests that add new F10 batch artifacts (>= 539) or new
acoustic_lab end-to-end CHAIN rounds (>= 126) while the freeze is active.

Override: PR label `freeze-override` (passed via PR_LABELS env) or
`FREEZE_OVERRIDE=1` in the environment. The override only bypasses this
guard; it does not change any other repository gate.

Runs offline under Python 3.8+; no third-party dependencies.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

F10_MIN_FROZEN = 539
CHAIN_MIN_FROZEN = 126

# Paths that are allowed to mention frozen numbers (indexes, changelog, this
# guard's own docs/tests).
F10_PATTERNS = (
    re.compile(r"^docs/research/frontend-evolution-v1/FE_F10_(\d+)(?:[_.].*)?$"),
)
CHAIN_PATTERNS = (
    re.compile(r"^research/experiments/end_to_end/CHAIN(\d+)(?:[_.].*)?$"),
    re.compile(r"^research/experiments/end_to_end/chain(\d+)\.json$"),
)


def frozen_paths(paths):
    """Return [(path, reason)] for every path that violates the freeze."""
    violations = []
    for raw in paths:
        path = raw.strip().replace("\\", "/")
        if not path:
            continue
        for pattern in F10_PATTERNS:
            match = pattern.match(path)
            if match and int(match.group(1)) >= F10_MIN_FROZEN:
                violations.append((path, "F10 batch >= %d is frozen" % F10_MIN_FROZEN))
                break
        else:
            for pattern in CHAIN_PATTERNS:
                match = pattern.match(path)
                if match and int(match.group(1)) >= CHAIN_MIN_FROZEN:
                    violations.append((path, "CHAIN round >= %d is frozen" % CHAIN_MIN_FROZEN))
                    break
    return violations


def changed_paths(base, head):
    """Return added/modified/renamed paths between two commits."""
    out = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=AMR", base, head],
        check=True, capture_output=True, text=True,
    ).stdout
    return [line for line in out.splitlines() if line.strip()]


def override_active(env, labels):
    if env.get("FREEZE_OVERRIDE", "") == "1":
        return True
    names = [item.strip() for item in (labels or "").split(",") if item.strip()]
    return "freeze-override" in names


def self_test():
    assert frozen_paths(["docs/research/frontend-evolution-v1/FE_F10_538_RESULTS.zh-CN.md"]) == []
    assert frozen_paths(["docs/research/frontend-evolution-v1/FE_F10_539_RESULTS.zh-CN.md"])
    assert frozen_paths(["docs/research/frontend-evolution-v1/FE_F10_539.results.json"])
    assert frozen_paths(["research/experiments/end_to_end/CHAIN125.zh-CN.md"]) == []
    assert frozen_paths(["research/experiments/end_to_end/CHAIN126.zh-CN.md"])
    assert frozen_paths(["research/experiments/end_to_end/chain126.json"])
    assert frozen_paths(["research/acoustic_lab/src/echo/echo.c"]) == []
    assert frozen_paths(["src/enhance/ap_ns.c"]) == []
    assert override_active({"FREEZE_OVERRIDE": "1"}, "")
    assert override_active({}, "foo,freeze-override")
    assert not override_active({}, "foo,bar")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--paths", nargs="*", help="explicit path list instead of git diff")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.paths is not None:
        paths = args.paths
    else:
        if not args.base or not args.head:
            parser.error("--base and --head are required unless --paths or --self-test is used")
        paths = changed_paths(args.base, args.head)
    violations = frozen_paths(paths)
    if not violations:
        print("research-freeze-guard: OK (%d changed paths, 0 frozen)" % len(paths))
        return 0
    if override_active(os.environ, os.environ.get("PR_LABELS", "")):
        print("research-freeze-guard: override active; allowing %d frozen paths" % len(violations))
        return 0
    for path, reason in violations:
        print("research-freeze-guard: REJECT %s (%s)" % (path, reason), file=sys.stderr)
    print(
        "ADR-0001 freezes new F10 batches (>= %d) and CHAIN rounds (>= %d). "
        "Add the `freeze-override` label only for an approved P1-P4 task."
        % (F10_MIN_FROZEN, CHAIN_MIN_FROZEN),
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
