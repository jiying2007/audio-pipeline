cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_mid_average.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE [=[/* Packed real FFT: add half of the channel difference. */
                change[k-20] = (ap_complex_t){.25f*((a.im+b.im)-(a.re+b.re)),
                                              .25f*((b.re-a.re)-(a.im-b.im))};]=]
[=[/* Preserve first-channel phase. Both unpacked bins have scale 2. */
                const float xr = a.re+b.re, xi = a.im-b.im;
                const float yr = a.im+b.im, yi = b.re-a.re;
                const float xx = xr*xr+xi*xi, yy = yr*yr+yi*yi;
                const float d = yy < xx ? .25f*(sqrtf(yy/xx)-1.f) : 0.f;
                change[k-20] = (ap_complex_t){d*xr, d*xi};]=] stream "${stream}")
if(NOT stream MATCHES "Preserve first-channel phase")
    message(FATAL_ERROR "Unexpected average source")
endif()
file(WRITE "${OUT}/follow_stream.c" "${stream}")
