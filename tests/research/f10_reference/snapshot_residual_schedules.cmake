cmake_minimum_required(VERSION 3.16)
set(base "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_history_snapshot.py")
file(SHA256 "${base}" sha)
if(NOT sha STREQUAL "a79ef0b07f34fe368ce96462a0f0b38d4df7cecc5883a21da35988c9da7ff5fe" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen evaluator and fresh output")
endif()
file(READ "${base}" code)
string(REPLACE "FE-F10-237. Rolling snapshots and three paired onset schedules." "FE-F10-299. One paired schedule against the frozen recovery matrix." code "${code}")
string(REPLACE "04ccd0f06c9d1a9b0add31936f36a881b7a4d38493d06de77b44821836687c92" "7aa23501b96a6c5bb627b9f171dfe712b837f09b722d02af8bb10869d9463dc1" code "${code}")
string(REPLACE "47e97415a0440034055efb8f9965e415a1b3f29b9e8b50b848d71385ab5f184a" "234a05996f2cb77d2680bebbdceca9cbf86b74466c3d4587417d3bbd3348a78b" code "${code}")
string(REPLACE [=[    for name in ("parent", "base", "candidate"):]=] [=[    cli.add_argument("schedule", choices=("pre","weak","early"))
    for name in ("base", "candidate"):]=] code "${code}")
string(REPLACE [=[    result = compare(args.parent, args.candidate, Path(str(args.candidate)+"san"), args.dry_run)]=] [=[    raw = REFERENCE.with_name("FE_F10_297.results.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "e29611574284bd6e6ee81ec3e66fcf9c35fd63d08610b41e1d7831d5b117774a":
        raise ValueError("recovery drift")
    result = json.loads(raw)["development"]
    if len(result["rows"]) != 80 or not result["met"]:
        raise ValueError("recovery failed")]=] code "${code}")
string(REPLACE "        raw = REFERENCE.with_name" [=[        if args.schedule != ("pre" if early == 2 else "early" if early else "weak"):
            continue
        raw = REFERENCE.with_name]=] code "${code}")
string(FIND "${code}" "    print(json.dumps(dict(recovery=" end)
if(end LESS 1)
    message(FATAL_ERROR "Missing output boundary")
endif()
string(SUBSTRING "${code}" 0 ${end} code)
file(WRITE "${OUT}" "${code}" [=[    test = tests[args.schedule]
    if not args.dry_run:
        if len(test["rows"]) != 48:
            raise ValueError("incomplete schedule")
        test["within_bound"] = all(not v["beyond"] for r in test["rows"] for v in r["rounding"].values())
        test["met"] = test["met"] and test["within_bound"]
    print(json.dumps(test, allow_nan=False))
]=])
