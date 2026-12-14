# Replay FE-F10-118 with the short-window evidence frozen in FE-F10-126.
set(src "${CMAKE_CURRENT_LIST_DIR}/onset_sweep.py")
file(SHA256 "${src}" sha)
if(NOT sha STREQUAL "fddada1c6b341b8311206917ae34e94316ebb10316da93e7f89d673c201291d4"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected original sweep and fresh output")
endif()
file(READ "${src}" body)
string(REPLACE [=[evidence("116.results", "6cb2a6834a0d65806e67b173ff42b86453d76284ebaf0e1b4bdd727528adcc99")]=]
               [=[evidence("126.results", "e7ef76c4eb4a7ac28607d1d98ba0a0850fa437c2acdd989b7ec395df7ec940ea")["development"]]=] updated "${body}")
if(body STREQUAL updated)
    message(FATAL_ERROR "Missing control evidence")
endif()
file(WRITE "${OUT}" "${updated}")
