cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "8f1a29382c0ea5be851ffa801546cc3fb772a4e80c7219771d166d6b47cdffdc" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 331 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "            gate_start(&correction, pause);" [=[            int returning = correction.missing && !pause;
            gate_start(&correction, pause);
            if (returning && fprintf(stderr, "%d %d %a %d %d\n", arm, f,
                    (double)correction.gate_score, (int)correction.repeated,
                    (int)correction.apply) < 0) return 25;]=] code "${code}")
file(WRITE "${OUT}" "${code}")
