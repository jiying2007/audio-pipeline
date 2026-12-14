cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_spatial_quarter.cmake")
file(READ "${OUT}/spatial.c" src)
string(REPLACE "static void process_bins(f10_spatial_t *s) {" [=[static void process_bins(f10_spatial_t *s) {
    double cross = 0., both = 0.;]=] src "${src}")
string(REPLACE "const float v = .5f*(p+power(y));" [=[const float v = .5f*(p+power(y));
            cross += (double)x.re*y.re+(double)x.im*y.im;
            both += v;]=] src "${src}")
string(REPLACE "const float delta = (float)(fmax(.5, (total-noise)/fmax(total, 1e-15))-1);" [=[const double common = both > 0. ? fmin(1., cross/both) : 0.;
    const float delta = (float)(fmax(common, fmax(.5, (total-noise)/fmax(total, 1e-15)))-1);]=] src "${src}")
if(NOT src MATCHES "cross/both" OR NOT src MATCHES "both \\+=")
    message(FATAL_ERROR "Unexpected midband source")
endif()
file(WRITE "${OUT}/spatial.c" "${src}")
