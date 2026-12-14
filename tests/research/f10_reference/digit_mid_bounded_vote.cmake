cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_mid_low_vote.cmake")
file(READ "${OUT}/spatial.c" src)
string(REPLACE "const float delta = (float)(fmax(common, fmax(.5, (total-noise)/fmax(total, 1e-15)))-1);"
[=[const double base_gain = fmax(.5, (total-noise)/fmax(total, 1e-15));
    const float delta = (float)(base_gain + .75*fmax(0., common-base_gain) - 1.);]=] src "${src}")
if(NOT src MATCHES "common-base_gain")
    message(FATAL_ERROR "Missing bounded boost")
endif()
file(WRITE "${OUT}/spatial.c" "${src}")
