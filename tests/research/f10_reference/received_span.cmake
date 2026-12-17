# Generate from the unmodified FE-F10-128 search plus FE-F10-133 test harness.
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "d02597e176cd5deca9e0d4bf3af5807d40c48d584d8b496b33186b6a358317cb"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-133 and fresh destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "const float *ref) {" "const float *ref, unsigned received) {" code "${code}")
string(REPLACE "    const float *end =" [=[    unsigned available = s->active_taps-lost;
    if (received && received < available) available = received;
    if (available < 160) return 0;
    const float *end =]=] code "${code}")
string(REPLACE "lag <= s->active_taps-lost-80" "lag <= available-80" code "${code}")
string(REPLACE "gap_expiry.inc" "received_span.inc" code "${code}")
string(REPLACE "estimated_span span = {0};" "unsigned span = 0;" code "${code}")
if(NOT code MATCHES "lag <= available-80" OR NOT code MATCHES "unsigned received")
    message(FATAL_ERROR "Missing span limit")
endif()
file(WRITE "${OUT}" "${code}")
