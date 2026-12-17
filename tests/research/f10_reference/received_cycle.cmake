# FE-F10-136. Only the repeated cycle must be received in full.
set(test "${CMAKE_CURRENT_LIST_DIR}/received_span.inc")
file(SHA256 "${BASE}" a)
file(SHA256 "${test}" b)
if(NOT a STREQUAL "452f21ef4ecba235d81093d46b134fb993f7ac521eeb1ed5746d4972178c0a71"
   OR NOT b STREQUAL "11182cffebdc19192325196be261513cab928469d738182e12bc528f82b15f6a"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-134 and fresh output")
endif()
file(READ "${BASE}" src)
file(READ "${test}" check)
string(REPLACE "received < available) available = received;" "received < available-80) available = received+80;" src "${src}")
string(REPLACE "ref, 159)) return 6;" "ref, 79)) return 6;" check "${check}")
string(REPLACE "ref, 160)) return 7;" "ref, 80)) return 7;" check "${check}")
string(REPLACE "    if (restore_period(&s, ref, 160) || !restore_period(&s, ref, 0)) return 8;"
[=[    if (!restore_period(&s, ref, 159) || s.history[AP_AEC_CAP-160] == -1.f) return 8;
    if (!restore_period(&s, ref, 160) || s.history[AP_AEC_CAP-160] != -1.f) return 11;]=] check "${check}")
string(REPLACE "#include \"received_span.inc\"" "${check}" src "${src}")
if(NOT src MATCHES "available = received[+]80" OR NOT src MATCHES "return 11")
    message(FATAL_ERROR "Missing adjustment or test")
endif()
file(WRITE "${OUT}" "${src}")
