cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "f95e729a50a6a3408972723ffb7b9d86f537facafc423b2e498166a6b6a50ab9" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 342 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "            gate_start(&correction, pause);" [=[            int returning = correction.missing && !pause;
            gate_start(&correction, pause);
            if (returning && fprintf(stderr, "%d %d %a %d %d\n", arm, f,
                    (double)correction.confidence, (int)correction.repeated,
                    (int)correction.apply) < 0) return 25;]=] code "${code}")
file(WRITE "${OUT}" "${code}")
