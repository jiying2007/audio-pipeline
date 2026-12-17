cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "7e777e2298696a8e3ed1fd0ed05dda474b663e17478ece8770631f05c20de221" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 314 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "            gate_start(&correction, pause);" [=[            int returning = correction.missing && !pause;
            gate_start(&correction, pause);
            if (returning && fprintf(stderr, "%d %d %a %d %d\n", arm, f,
                    (double)correction.confidence, (int)correction.repeated,
                    (int)correction.apply) < 0) return 25;]=] code "${code}")
file(WRITE "${OUT}" "${code}")
