cmake_minimum_required(VERSION 3.16)
project(f10_peak C)
add_subdirectory(.. reference EXCLUDE_FROM_ALL)
set(src "${CMAKE_CURRENT_SOURCE_DIR}/../../../../src")
set(ns "${src}/enhance/ap_ns.c")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${ns}")
file(SHA256 "${ns}" digest)
if(NOT digest STREQUAL "92e35db7f13269d52ae9b01b5b5b830813940e1397b40ca6fdf659fa9dc78e3b")
    message(FATAL_ERROR "FE-F10-33 requires the pinned gain path")
endif()
file(READ "${ns}" source)
string(REPLACE "const float re = s->spectrum[k].re;"
    "#include \"peak.inc\"\n        const float re = s->spectrum[k].re;" body "${source}")
string(REPLACE "noise = noise_result.noise;"
    "noise = noise_result.noise;
        if (center >= 0 && abs((int)k-center) <= 2 && old > 0 && noise > old*1.005f) {
            noise = old*1.005f;
            s->noise_tracker.estimate[k] = noise;
            if (fputc(1, stderr) == EOF) exit(8);
        }" body "${body}")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/enhance/ap_ns.c" "#include <stdlib.h>\n${body}")
add_executable(f10_peak ../replay.c)
target_compile_features(f10_peak PRIVATE c_std_11)
target_compile_options(f10_peak PRIVATE -Wall -Wextra -Werror)
target_include_directories(f10_peak PRIVATE "${CMAKE_CURRENT_BINARY_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}" "${src}")
target_compile_definitions(f10_peak PRIVATE $<TARGET_PROPERTY:audio_pipeline,COMPILE_DEFINITIONS>)
target_link_libraries(f10_peak PRIVATE audio_pipeline)
