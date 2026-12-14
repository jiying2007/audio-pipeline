cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_spatial_quarter.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE "change[k-20] = (ap_complex_t){correction*(a.re+b.re), correction*(a.im-b.im)};"
[=[/* Preserve the common component when no release was requested. */
            const float yr = release_requested ? 0.f : a.im+b.im;
            const float yi = release_requested ? 0.f : b.re-a.re;
            change[k-20] = (ap_complex_t){correction*((a.re+b.re)-yr),
                                         correction*((a.im-b.im)-yi)};]=] stream "${stream}")
if(NOT stream MATCHES "Preserve the common component")
    message(FATAL_ERROR "Unexpected quarter correction")
endif()
file(WRITE "${OUT}/follow_stream.c" "${stream}")
