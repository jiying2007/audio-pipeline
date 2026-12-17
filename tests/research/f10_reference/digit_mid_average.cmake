cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/attack_cross_wave.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE "if (mask && release_requested) {\n        for" "if (mask) {\n        for" stream "${stream}")
string(REPLACE "change[k-20] = (ap_complex_t){-.25f*(a.re+b.re), -.25f*(a.im-b.im)};"
[=[if (release_requested) {
                change[k-20] = (ap_complex_t){-.25f*(a.re+b.re), -.25f*(a.im-b.im)};
            } else {
                /* Packed real FFT: add half of the channel difference. */
                change[k-20] = (ap_complex_t){.25f*((a.im+b.im)-(a.re+b.re)),
                                              .25f*((b.re-a.re)-(a.im-b.im))};
            }]=] stream "${stream}")
string(REPLACE [=[    } else if (mask) {
        for (int k = 20; k < 68; ++k)
            s->data[k] = s->data[320-k] = (ap_complex_t){0, 0};
    }]=] "    }" stream "${stream}")
if(stream MATCHES "mask && release_requested" OR stream MATCHES "else if .mask." OR
   NOT stream MATCHES "Packed real FFT")
    message(FATAL_ERROR "Unexpected intervention source")
endif()
file(WRITE "${OUT}/follow_stream.c" "${stream}")
