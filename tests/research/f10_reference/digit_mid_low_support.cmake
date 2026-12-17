cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_mid_floor.cmake")
file(READ "${OUT}/spatial.c" src)
string(REPLACE "double cross = 0., both = 0.;" [=[double cross = 0., both = 0.;
    double low_cross = 0., low_sum = 0.;
    for (int k = 6; k < 20; ++k) {
        const ap_complex_t a = s->data[k], b = s->data[320-k];
        const double xr = (double)a.re+b.re, xi = (double)a.im-b.im;
        const double yr = (double)a.im+b.im, yi = (double)b.re-a.re;
        low_cross += 2.*(xr*yr+xi*yi);
        low_sum += xr*xr+xi*xi+yr*yr+yi*yi;
    }
    const int low_support = low_sum > 0. && low_cross >= low_sum/sqrt(2.);]=] src "${src}")
string(REPLACE "common = both >" "common = low_support && both >" src "${src}")
if(NOT src MATCHES "low_support && both")
    message(FATAL_ERROR "Missing low support")
endif()
file(WRITE "${OUT}/spatial.c" "${src}")
