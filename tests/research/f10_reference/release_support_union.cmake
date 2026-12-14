cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "6b99f40ed0ab7d24fa9ae058b6fb3a51c1fdbe78eb569e68334efe45b2628c2f" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 360 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-360." "FE-F10-361. Union." code "${code}")
string(REPLACE "    setup, load = setups([]), sources()" [=[    previous = evidence("360.results", "37f80fee51539213ccd7750d2af7cf0b7e3bd1deb2ab5beb04619bbd93b49e68")["development"]["rows"]
    changed = {r["index"]: r["changed"] for r in previous}
    setup, load = setups([]), sources()]=] code "${code}")
string(REPLACE "        request = x@weights > threshold" [=[        raw = x@weights > threshold
        baseline = (bits & 2) != 0
        if np.flatnonzero((raw != baseline) & (bits >= 4)).tolist() != changed[i]:
            raise ValueError("standalone drift")
        request = raw | baseline
        if np.any(baseline & ~request):
            raise ValueError("lost decision")]=] code "${code}")
string(REPLACE [=[        if (s["false"], s["n"]-s["requested"]) != (fold["false_views"], fold["misses"]):]=]
[=[        if s["false"] < fold["false_views"] or s["n"]-s["requested"] > fold["misses"] or s["error"] != 0:]=] code "${code}")
if(NOT code MATCHES "standalone drift" OR NOT code MATCHES "or s.*error.*!= 0")
    message(FATAL_ERROR "Substitution failed")
endif()
file(WRITE "${OUT}" "${code}")
