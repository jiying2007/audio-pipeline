cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "ad7e90f7f707141656a4c866fd9dc90a3409fca48411f63eb84fae5d75beb70f" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 331 parallel driver and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-331." "FE-F10-343." code "${code}")
string(REPLACE "41c71fe9d64b0f6383a2a05250419d2b1b85b918f1c8588dbc349c9403740a3a" "0415b3614cc6ff9e6b1e7791c9014de4651aef807e50e158b44538252f0a6f1a" code "${code}")
string(REPLACE "2ec40f3639361db62d601ab94dac19cae33a082f407560ab3432ec2d05b3bb0d" "52fe7fa774a43edf2ceb409ff9f97a9b83c5e45ced636d08b2ef3965e99a0e8a" code "${code}")
string(REPLACE "    args = cli.parse_args()" [=[    cli.add_argument("window_pin")
    args = cli.parse_args()
    raw = REFERENCE.with_name("FE_F10_342.results.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.window_pin:
        raise ValueError("window identity")
    active = {}
    for entry in json.loads(raw)["development"]["rows"]:
        if entry["arm"] == "single" and entry["gain"]:
            k = tuple(entry["key"])
            if active.setdefault(k, entry["recovery"]) != entry["recovery"]:
                raise ValueError("inconsistent anchor")
    if len(active) != 4:
        raise ValueError("missing anchors")]=] code "${code}")
string(REPLACE "        branches = {}" [=[        previous = rows(314, "55c9e0d1545598eb992b34f8b4a7ce05496c257975e9fc7983ad0adb570ed4ac")
        branches = {}]=] code "${code}")
string(REPLACE [=[            for b, c, v in zip(base, long, result["rows"]):
                if v[arm] not in (b[arm], c[arm]):
                    raise ValueError("unexpected branch")]=] [=[            seen = set()
            for b, c, v, old in zip(base, long, result["rows"], previous):
                k = v["case"], v["channel"], v["frames"]
                if k != (old["case"], old["channel"], old["frames"]) or old[arm] not in (b[arm], c[arm]):
                    raise ValueError("historical branch")
                if arm == "single" and k in active:
                    if old[arm] == b[arm] or v[arm]["total"]["delta_db"] != active[k]:
                        raise ValueError("window score drift")
                    seen.add(k)
                elif v[arm] != old[arm]:
                    raise ValueError("outside window drift")]=] code "${code}")
string(REPLACE "            branches[arm] = counts" [=[            if arm == "single" and seen != set(active):
                raise ValueError("coverage")
            branches[arm] = counts]=] code "${code}")
string(REPLACE "    print(json.dumps(result" [=[    if not args.dry_run:
        result["met"] &= all(v["worse"] == 0 for v in result["summary"].values())
    print(json.dumps(result]=] code "${code}")
file(WRITE "${OUT}" "${code}")
