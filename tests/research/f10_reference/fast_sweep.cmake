# Carry forward the exact F10-118 timing test, changing the short-run candidate record.
set(src "${CMAKE_CURRENT_LIST_DIR}/onset_sweep.py")
file(SHA256 "${src}" sha)
if(NOT sha STREQUAL "fddada1c6b341b8311206917ae34e94316ebb10316da93e7f89d673c201291d4"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen onset sweep and fresh output")
endif()
file(READ "${src}" body)
string(REPLACE "116.results\", \"6cb2a6834a0d65806e67b173ff42b86453d76284ebaf0e1b4bdd727528adcc99"
               "120_DEV\", \"${CONTROL_SHA}" updated "${body}")
if(body STREQUAL updated)
    message(FATAL_ERROR "Missing short-run evidence anchor")
endif()
file(WRITE "${OUT}" "${updated}")
