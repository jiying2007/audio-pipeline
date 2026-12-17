cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "4cd6a62e539e2eaa8d4da9997b9df7e4569d39d2ebd1ad967a5cf9bd07be0d8b" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 387 source and unused output")
endif()
file(READ "${BASE}" code)
string(REPLACE "            out[i] = (float)value;\n            c->residue = value - out[i];"
[=[            const float corrected = (float)value;
            c->residue = value - corrected;
            if (!c->repeated || offset < 48u) out[i] = corrected;]=] code "${code}")
if(NOT code MATCHES "offset < 48u")
    message(FATAL_ERROR "Missing write mask")
endif()
file(WRITE "${OUT}" "${code}")
