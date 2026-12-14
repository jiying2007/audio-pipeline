cmake_minimum_required(VERSION 3.16)
set(base "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_history_snapshot.py")
file(SHA256 "${base}" sha)
if(NOT sha STREQUAL "a79ef0b07f34fe368ce96462a0f0b38d4df7cecc5883a21da35988c9da7ff5fe" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen evaluator and fresh output")
endif()
file(READ "${base}" source)
string(FIND "${source}" "def weak_test(" end)
if(end LESS 1)
    message(FATAL_ERROR "Missing evaluation boundary")
endif()
string(SUBSTRING "${source}" 0 ${end} code)
string(REPLACE "FE-F10-237. Rolling snapshots and three paired onset schedules." "FE-F10-314. Recovery only." code "${code}")
string(REPLACE "04ccd0f06c9d1a9b0add31936f36a881b7a4d38493d06de77b44821836687c92" "f8abfc3bf2f36ebadb527022c8303c7c3400596b72a8a4e46683344303a63204" code "${code}")
string(REPLACE "47e97415a0440034055efb8f9965e415a1b3f29b9e8b50b848d71385ab5f184a" "4b58384bc5f318c2d6394f1a6542dde89a4faeff8130d19ea64c18639053f67e" code "${code}")
file(WRITE "${OUT}" "${code}" [=[if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    result = compare(args.parent, args.candidate, Path(str(args.candidate)+"san"), args.dry_run)
    if not args.dry_run and len(result["rows"]) != 80:
        raise ValueError("incomplete recovery")
    if not args.dry_run:
        base = rows(136, "2996f2bf755dcb5f2064252296f573d1b4fc7197333284f4d0c0916e2d8ac1ea")
        long = rows(293, "5328595b2521be23df4838b5a0f34260b3b165194b09adc4c413a7e7bd8a8c34")
        branches = {}
        for arm in ("single", "double"):
            counts = dict(baseline=0, corrected=0, identical=0)
            for b, c, v in zip(base, long, result["rows"]):
                if v[arm] not in (b[arm], c[arm]):
                    raise ValueError("unexpected branch")
                key = "identical" if b[arm] == c[arm] else "baseline" if b[arm] == v[arm] else "corrected"
                counts[key] += 1
            branches[arm] = counts
        result["branches"] = branches
        result["met"] &= all(r["baseline"] and r["corrected"] for r in branches.values())
        short = {}
        for label in ("single", "double"):
            deltas = [v[label]["total"]["delta_db"] - b[label]["total"]["delta_db"]
                      for v, b in zip(result["rows"], base) if v["frames"] <= 3]
            short[label] = sum(int(x < 0) - int(x > 0) for x in deltas)
        result["short_net"] = short
        result["met"] &= short == {"single": 4, "double": 2}
    print(json.dumps(result, allow_nan=False))
]=])
