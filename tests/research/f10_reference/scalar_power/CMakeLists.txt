cmake_minimum_required(VERSION 3.16)
project(f10_scalar_power C)
add_subdirectory(../shared shared EXCLUDE_FROM_ALL)
get_filename_component(base ".." ABSOLUTE)
set(original "${base}/rolling_path.c")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${original}")
file(SHA256 "${original}" digest)
if(NOT digest STREQUAL "bc15b7e266ec72506009bfd38e3e2854ddec506b3638d174be9dcca1d600bf3a")
    message(FATAL_ERROR "Unreviewed residual estimator")
endif()
file(READ "${original}" code)
string(REPLACE ", power[LAGS];" ";" code "${code}")
string(REPLACE "int64_t power = dot(r+HOP, r+HOP, WINDOW);"
    "const int64_t zero = dot(r+HOP, r+HOP, WINDOW);
    int64_t power = zero, primary = 0, secondary = 0;" code "${code}")
string(REPLACE "s->power[d] = power;" "" code "${code}")
string(REPLACE "k = d;" "k = d; primary = power;" code "${code}")
string(REPLACE "unsigned j = 0;" "unsigned j = 0;
        power = zero;" code "${code}")
string(REPLACE "if (d >= length || d == k || !s->power[d]) continue;"
    "/* Advance even for the primary lag and zero-energy windows. */
            if (d) {
                const int32_t x = q[HOP], z = q[WINDOW+HOP];
                power += (int64_t)x*x - (int64_t)z*z;
            }
            if (d >= length || d == k || !power) continue;" code "${code}")
string(REPLACE "j = d;" "j = d; secondary = power;" code "${code}")
string(REPLACE "s->power[d]" "power" code "${code}")
string(REPLACE "s->power[k]" "primary" code "${code}")
string(REPLACE "s->power[j]" "secondary" code "${code}")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/scalar.c" "${code}")
file(READ "${CMAKE_CURRENT_BINARY_DIR}/shared/shared.c" stream)
string(REPLACE "${original}" "scalar.c" stream "${stream}")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/probe.c" "${stream}")
get_target_property(sources f10_stream SOURCES)
list(REMOVE_ITEM sources "${CMAKE_CURRENT_BINARY_DIR}/shared/shared.c")
set_property(TARGET f10_stream PROPERTY SOURCES "${CMAKE_CURRENT_BINARY_DIR}/probe.c;${sources}")
target_include_directories(f10_stream BEFORE PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/shared")
set_property(TARGET f10_stream PROPERTY RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
add_executable(original_power "${original}")
add_executable(scalar_power scalar.c)
foreach(target original_power scalar_power)
    target_compile_definitions(${target} PRIVATE F10_HOST)
    target_compile_options(${target} PRIVATE -Wall -Wextra -Werror -UNDEBUG -ffp-contract=off)
endforeach()
add_custom_target(f10_scalar DEPENDS f10_ring original_power scalar_power)
