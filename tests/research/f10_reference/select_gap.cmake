# Compose the unmodified period estimator and the frozen repeat-gap driver.
set(src "${CMAKE_CURRENT_LIST_DIR}/period_gap.c")
file(SHA256 "${src}" hash)
if(NOT hash STREQUAL "2a35ea765b62ee9ca525f775b596ffef57d0ffd8c6e6c5a1a7fd56c483c63265"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
  message(FATAL_ERROR "Expected frozen period estimator and a fresh output")
endif()
file(READ "${src}" body)
string(FIND "${body}" "static void period_process" pos)
if(pos LESS 1)
  message(FATAL_ERROR "Missing estimator boundary")
endif()
string(SUBSTRING "${body}" 0 ${pos} estimator)
file(WRITE "${OUT}" "${estimator}\n#include \"select_gap.inc\"\n")
