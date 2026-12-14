cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_spatial_gain.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE "change[k-20] = (ap_complex_t){-.25f*(a.re+b.re), -.25f*(a.im-b.im)};"
[=[const float correction = release_requested ? -.25f : -.125f;
            change[k-20] = (ap_complex_t){correction*(a.re+b.re), correction*(a.im-b.im)};]=] stream "${stream}")
if(NOT stream MATCHES "const float correction")
    message(FATAL_ERROR "Unexpected midband correction")
endif()
file(WRITE "${OUT}/follow_stream.c" "${stream}")
