# Keep the archived EV2 evaluator immutable. Rebind only the candidate receipt.
set(src "${CMAKE_CURRENT_LIST_DIR}/period_external.py")
file(SHA256 "${src}" hash)
if(NOT hash STREQUAL "a6ad4256d783fb965404308f18be2f17294218410ae5d340f67ce97ea6492ed0"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
  message(FATAL_ERROR "Expected frozen EV2 evaluator and a fresh output")
endif()
file(READ "${src}" code)
string(REPLACE "FE_F10_107.results.json" "FE_F10_110.results.json" bound "${code}")
if(code STREQUAL bound)
  message(FATAL_ERROR "Missing candidate receipt")
endif()
file(WRITE "${OUT}" "${bound}")
