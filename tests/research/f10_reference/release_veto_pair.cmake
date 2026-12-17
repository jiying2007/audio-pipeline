cmake_minimum_required(VERSION 3.16)
if(EXISTS "${OUT}")
    message(FATAL_ERROR "Fresh OUT required")
endif()
file(MAKE_DIRECTORY "${OUT}")
include("${CMAKE_CURRENT_LIST_DIR}/phase_release_trace.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE "if (release) return 0;" "if (release && !veto) return 0;" stream "${stream}")
file(WRITE "${OUT}/follow_stream.c" "static int veto;\n${stream}")
file(READ "${OUT}/follow_probe.c" probe)
string(REPLACE "int vote = follow_step(&a, input, flag, out);" [=[if (flag != 1 && flag != 2) return 16;
        veto = flag == 2;
        int vote = follow_step(&a, input, 1, out);]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")
