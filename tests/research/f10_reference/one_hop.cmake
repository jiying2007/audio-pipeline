# Offline intervention only, one active stream per probe process.
file(SHA256 "${BASE}/follow_stream.c" sha)
if(NOT sha STREQUAL "ca8596872f4d5931048ffb912ab7b893afd822b07f2711ef76f16d1a280c2145")
    message(FATAL_ERROR "Expected FE-F10-116")
endif()
file(READ "${BASE}/follow_stream.c" code)
string(REPLACE "static int decision(follow_stream *f) {"
    "static int decision(follow_stream *f) {\n    static unsigned index;\n    const unsigned hop = index++;" code "${code}")
string(REPLACE "&& fmax(ref, upper) <= fmax(ref, prev_high)"
    "&& (hop == 157 || fmax(ref, upper) <= fmax(ref, prev_high))" code "${code}")
if(NOT code MATCHES "hop == 157")
    message(FATAL_ERROR "Missing intervention")
endif()
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${code}")
