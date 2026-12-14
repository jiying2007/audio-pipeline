cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_spatial_quarter.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE "transform(s, 1);" [=[/* Isolate the unmasked path without changing the estimator. */
    if (!mask) {
        for (int k = 20; k < 68; ++k)
            s->data[k] = s->data[320-k] = (ap_complex_t){0, 0};
    }
    transform(s, 1);]=] stream "${stream}")
if(NOT stream MATCHES "Isolate the unmasked path")
    message(FATAL_ERROR "Missing inverse transform")
endif()
file(WRITE "${OUT}/follow_stream.c" "${stream}")
