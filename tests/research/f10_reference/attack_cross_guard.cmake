cmake_minimum_required(VERSION 3.16)
include("${CMAKE_CURRENT_LIST_DIR}/release_attack_guard.cmake")
file(READ "${OUT}/follow_stream.c" stream)
string(REPLACE "if (10.0 * mid <= 2.0 * preceding) return 0;" [=[if (10.0 * mid <= 2.0 * preceding) return 0;
        if (curve[2] / fmax(energy, 1e-15) >= 13.0 / 32.0) return 0;]=] stream "${stream}")
file(WRITE "${OUT}/follow_stream.c" "${stream}")
