cmake_minimum_required(VERSION 3.16)
if(EXISTS "${OUT}")
    message(FATAL_ERROR "Fresh OUT required")
endif()
file(MAKE_DIRECTORY "${OUT}")
include("${CMAKE_CURRENT_LIST_DIR}/phase_release_trace.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE "if (release) return 0;" [=[
    if (release) {
        if (n < 11) return 0;
        const double preceding = (levels - mid) + f->level[(pos+101-10)%101];
        if (10.0 * mid <= 2.0 * preceding) return 0;
    }]=] stream "${stream}")
file(WRITE "${OUT}/follow_stream.c" "${stream}")
file(READ "${BASE}/follow_probe.c" probe)
file(WRITE "${OUT}/follow_probe.c" "${probe}")
