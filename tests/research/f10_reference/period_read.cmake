# Trace successful writes in the original two-lag probe, including single recovery.
file(SHA256 "${PAIR}" sha)
if(NOT sha STREQUAL "9bfb4e46f1d4bde38f0bfbfa0775996189bcb94ecbdd4a39b37973f93188535c"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-128 and fresh destination")
endif()
file(READ "${PAIR}" code)
string(REPLACE "    if (!(gain > 0)) return;" [=[    if (!(gain > 0)) return;
    fprintf(stderr, "%u %u %u\n", observation, lost, period);]=] code "${code}")
string(REPLACE "    if (valid && enabled && samples == 160)" "    ++observation;\n    if (valid && enabled && samples == 160)" code "${code}")
if(NOT code MATCHES "fprintf")
    message(FATAL_ERROR "Missing trace")
endif()
file(WRITE "${OUT}" "#include <stdio.h>\nstatic unsigned observation;\n${code}")
