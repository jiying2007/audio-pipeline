cmake_minimum_required(VERSION 3.16)
project(f10_lag2_guard C)
add_subdirectory(../rolling_guard parent EXCLUDE_FROM_ALL)
set(base "${CMAKE_CURRENT_BINARY_DIR}/parent/direction.c")
file(SHA256 "${base}" digest)
if(NOT digest STREQUAL "43d3736f9140051ae3fc0b072c7d25ab11684b1a1312bba422a35dd88e43eb08")
    message(FATAL_ERROR "Expected FE-F10-160 driver")
endif()
file(READ "${base}" code)
set(condition "c > 0 && 2*c*c >= a*b")
set(helper [=[
static int negative_lag2(const double *v) {
    double sum = 0;
    for (unsigned j = 2; j < FRAME; ++j) sum += v[j]*v[j-2];
    return sum < 0;
}
]=])
string(REPLACE "${condition}" "c > 0 && (2*c*c >= a*b || negative_lag2(s->pending))" revised "${code}")
if(revised STREQUAL code)
    message(FATAL_ERROR "Missing direction gate")
endif()
set(driver "${CMAKE_CURRENT_BINARY_DIR}/direction.c")
string(REPLACE "static int start(" "${helper}\nstatic int start(" revised "${revised}")
file(WRITE "${driver}" "${revised}")
get_target_property(sources f10_stream SOURCES)
list(REMOVE_ITEM sources "${base}")
set_property(TARGET f10_stream PROPERTY SOURCES "${driver};${sources}")
set_property(TARGET f10_stream PROPERTY RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
