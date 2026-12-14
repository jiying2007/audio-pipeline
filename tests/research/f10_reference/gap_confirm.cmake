# FE-F10-146 uses the current input flag to confirm the delayed output flag.
if(NOT OUT OR EXISTS "${OUT}")
  message(FATAL_ERROR "Expected unused OUT")
endif()
set(confirmed "${OUT}")
set(OUT "${confirmed}.cubic")
include("${CMAKE_CURRENT_LIST_DIR}/gap_cubic.cmake")
file(READ "${target}" code)
string(REPLACE "if (s->previous)" "if (s->previous && missing)" code "${code}")
string(REPLACE "process(&a, 2, x) || process(&a, 0, x)"
  "process(&a, 2, x) || process(&a, 1, x)" code "${code}")
file(WRITE "${confirmed}" "${code}")
