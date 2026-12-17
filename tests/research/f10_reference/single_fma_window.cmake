cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "cbb1f0fe495a0e5bdad5adb8765cd8d7e93244cffa592f387cfce652ebfb814b" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 337 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "        if (c->apply && i+1 < c->live && c->confidence > 0) {" [=[        const unsigned offset = 768u - c->live + i;
        if (c->apply && i+1 < c->live && c->confidence > 0 &&
            (c->repeated || (offset >= 448u && offset < 640u))) {]=] code "${code}")
file(WRITE "${OUT}" "${code}")
