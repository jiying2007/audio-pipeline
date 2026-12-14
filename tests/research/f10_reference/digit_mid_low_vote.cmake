cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/digit_mid_center_peak.cmake")
file(READ "${OUT}/spatial.h" header)
string(REPLACE "unsigned pos, count;" "unsigned pos, count, low_votes;" header "${header}")
file(WRITE "${OUT}/spatial.h" "${header}")
file(READ "${OUT}/spatial.c" src)
string(REPLACE "const int low_support = low_sum > 0." [=[/* A trailing median comparison needs only one bit per observation. */
    const unsigned valid = low_sum > 0. && low_cross >= .924*low_sum;
    s->low_votes = (((s->count ? s->low_votes : 0u) << 1) | valid) & 31u;
    unsigned count = 0;
    for (unsigned bits = s->low_votes; bits; bits >>= 1) count += bits & 1u;
    const int low_support = count >= 3 && low_sum > 0.]=] src "${src}")
if(NOT src MATCHES "low_votes")
    message(FATAL_ERROR "Missing causal vote")
endif()
file(WRITE "${OUT}/spatial.c" "${src}")
