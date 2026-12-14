cmake_minimum_required(VERSION 3.16)
set(dest "${OUT}")
if(EXISTS "${dest}")
    message(FATAL_ERROR "Expected fresh output")
endif()
set(OUT "${dest}.291")
include("${CMAKE_CURRENT_LIST_DIR}/snapshot_interval.cmake")
file(SHA256 "${OUT}" digest)
if(NOT digest STREQUAL "9f0b4d632339f17512e63f6435eed80c6e150f47d1062ab57b720b1f660ebdb1")
    message(FATAL_ERROR "Unexpected interval probe")
endif()
file(READ "${OUT}" source)
string(REPLACE "static void correct_output" "static float trace[2][160];\nstatic void correct_output" source "${source}")
string(REPLACE "if (i+1 < c->live" [=[trace[0][i] = e;
        trace[1][i] = 0.f;
        if (i+1 < c->live]=] source "${source}")
string(REPLACE "out[i] -= c->confidence*delta;" [=[trace[1][i] = c->confidence*delta;
            out[i] -= c->confidence*delta;]=] source "${source}")
string(REPLACE "advance_correction(&correction);" [=[if ((arm == 2 || arm == 4) && f >= 203 && f < 208 &&
                fwrite(trace, sizeof(trace), 1, stderr) != 1) return 5;
            advance_correction(&correction);]=] source "${source}")
file(WRITE "${dest}" "${source}")
