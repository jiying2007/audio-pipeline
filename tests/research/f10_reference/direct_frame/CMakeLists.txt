cmake_minimum_required(VERSION 3.16)
project(f10_direct_frame C)
add_subdirectory(../compact_corr compact EXCLUDE_FROM_ALL)
set(base "${CMAKE_CURRENT_BINARY_DIR}/compact")
file(SHA256 "${base}/borrow.c" driver)
file(SHA256 "${base}/borrow.inc" algorithm)
if(NOT driver STREQUAL "6f10359e2c6c8a6fec7284cfd21f340599e01612aadca18f06b307cdd5ac0f41"
   OR NOT algorithm STREQUAL "79b5224648d1b8dc08e281f320ded780210e80aed227d6816b01aef43e2d5a6d")
    message(FATAL_ERROR "Expected frozen F10-112")
endif()
file(READ "${base}/borrow.c" code)
string(REPLACE "    float protected[FRAME];" "" code "${code}")
string(REPLACE "float *y = s->protected;" "float *y = out;
#ifdef F10_POISON
    for (unsigned i = 0; i < FRAME; ++i) out[i] = p->work[i] = NAN;
#endif" code "${code}")
# The next push overwrites work. The two original trace frames are unchanged.
string(REPLACE "memcpy(out, y, FRAME*sizeof(float));"
    "if (trace) memcpy(p->work, y, FRAME*sizeof(float));" code "${code}")
string(REPLACE "fwrite(s.protected, sizeof(s.protected), 1, stdout)"
    "fwrite(s.core.work, FRAME*sizeof(float), 1, stdout)" code "${code}")
# In the paired reset check, compare traced and untraced calls on identical input.
string(REPLACE "int b = stream_step(&other, pair, quiet, NULL);"
    "int b = stream_step(&other, pair, quiet, trace);" code "${code}")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/direct.c" "${code}")
foreach(target f10_stream f10_history)
    get_target_property(sources ${target} SOURCES)
    list(REMOVE_ITEM sources "${base}/borrow.c")
    set_property(TARGET ${target} PROPERTY SOURCES "${CMAKE_CURRENT_BINARY_DIR}/direct.c;${sources}")
    target_include_directories(${target} BEFORE PRIVATE "${base}")
    set_property(TARGET ${target} PROPERTY RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
endforeach()
set_property(TARGET check_corr PROPERTY RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
