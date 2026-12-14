cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_mid_bounded_vote.cmake")
file(READ "${OUT}/spatial.c" src)
string(REPLACE "const float delta = (float)(base_gain + .75*fmax(0., common-base_gain) - 1.);"
[=[const double gain = common > base_gain
        ? sqrt(.25*base_gain*base_gain + .75*common*common) : base_gain;
    const float delta = (float)(gain-1.);]=] src "${src}")
if(NOT src MATCHES "gain = common > base_gain")
    message(FATAL_ERROR "Missing power interpolation")
endif()
file(WRITE "${OUT}/spatial.c" "${src}")
