# FE-F10-99. Generate isolated C and Python variants with checked edit anchors.
file(SHA256 "${BASE}/follow_stream.c" c)
file(SHA256 "${CMAKE_CURRENT_LIST_DIR}/hop_rise.py" py)
if(NOT c STREQUAL "314eb2ee3a10f26a6ee11d68b75d2596d87be4dd7854c47b83a87c0b0183231c"
   OR NOT py STREQUAL "5f8e3819a623fa33f4b3549c1807eca3e822850867e3d42033e784fa3813a370")
    message(FATAL_ERROR "FE-F10-98 baseline changed")
endif()
function(substitute name old new)
    string(FIND "${${name}}" "${old}" at)
    if(at LESS 0)
        message(FATAL_ERROR "Missing anchor: ${old}")
    endif()
    string(REPLACE "${old}" "${new}" result "${${name}}")
    set(${name} "${result}" PARENT_SCOPE)
endfunction()
file(READ "${BASE}/follow_stream.c" body)
file(READ "${CMAKE_CURRENT_LIST_DIR}/hop_rise.py" test)
substitute(body "rise = levels*fmax(ref, prev_high) > 2*prev_mid*fmax(ref, upper);"
[=[const double current = levels/fmax(1., upper/ref);
        const double previous = prev_mid/fmax(1., prev_high/ref);
        rise = current > previous+2*f->background;]=])
substitute(test "FE-F10-98" "FE-F10-99")
substitute(test "q[i-9] > 2*q[i-10]" "q[i-9] > q[i-10]+2/10")
substitute(test "((4., 0), (4.01, 2))" "((2.2, 0), (2.21, 2))")
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${body}")
file(WRITE "${OUT}/retest.py" "${test}")
