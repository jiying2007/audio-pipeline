# FE-F10-147 keeps the two preceding flags in the stream state.
if(NOT OUT OR EXISTS "${OUT}")
  message(FATAL_ERROR "Expected unused OUT")
endif()
set(delayed "${OUT}")
set(OUT "${delayed}.cubic")
include("${CMAKE_CURRENT_LIST_DIR}/gap_cubic.cmake")
file(READ "${target}" code)
string(REPLACE "if (s->previous)" "if (s->previous == 3u)" code "${code}")
string(REPLACE "s->previous = (unsigned)missing;"
  "s->previous = ((s->previous << 1) | (unsigned)missing) & 3u;" code "${code}")
string(REPLACE "process(&a, 2, x) || process(&a, 0, x)"
  "process(&a, 2, x) || process(&a, 1, x) || x[0] != 8 || process(&a, 0, x)" code "${code}")
file(WRITE "${delayed}" "${code}")
