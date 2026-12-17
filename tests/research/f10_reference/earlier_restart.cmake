# Offline FE-F10-125. Move the frozen intervention and its assertion by one hop.
set(src "${CMAKE_CURRENT_LIST_DIR}/delayed_restart.cmake")
set(test "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_delayed_restart.py")
file(SHA256 "${src}" a)
file(SHA256 "${test}" b)
if(NOT a STREQUAL "1ac99531f748d1307f5dbb9e3b9e3d9b466de5d43a68c2c86a5a4e4ff7ce42bd"
   OR NOT b STREQUAL "ce6b67a53d43a81f67995f77e7770de9fac066e6c959795189a5fb639d500e23"
   OR EXISTS "${OUT}/early.py" OR NOT IS_ABSOLUTE "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-124 inputs and fresh directory")
endif()
file(READ "${src}" gen)
string(REPLACE "159" "158" gen "${gen}")
file(WRITE "${OUT}/early.cmake" "${gen}")
include("${OUT}/early.cmake")
file(READ "${test}" code)
string(REPLACE "158" "157" code "${code}")
string(REPLACE "124. Force one restart when all shifted bursts have begun" "125. Force restart one hop earlier" code "${code}")
file(WRITE "${OUT}/early.py" "${code}")
