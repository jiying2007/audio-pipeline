# FE-F10-120. Preserve the high-band hold except for a strict doubling.
file(SHA256 "${BASE}/follow_stream.c" c)
file(SHA256 "${BASE}/retest.py" py)
if(NOT c STREQUAL "ca8596872f4d5931048ffb912ab7b893afd822b07f2711ef76f16d1a280c2145"
   OR NOT py STREQUAL "017c8717468e1483afeaadc8cd849f566705ecaa512aba5070213c53eb72e4fa")
    message(FATAL_ERROR "Expected frozen FE-F10-116")
endif()
file(READ "${BASE}/follow_stream.c" body)
file(READ "${BASE}/retest.py" test)
string(REPLACE "&& fmax(ref, upper) <= fmax(ref, prev_high)"
    "&& (fmax(ref, upper) <= fmax(ref, prev_high) || current > 2*previous)" body "${body}")
string(REPLACE "FE-F10-116" "FE-F10-120" test "${test}")
string(REPLACE "and factor[i-9] <= factor[i-10]"
    "and (factor[i-9] <= factor[i-10] or q[i-9] > 2*q[i-10])" test "${test}")
string(REPLACE "    prior = triple.evidence"
[=[    for last, value in ((4., 0), (4.01, 2)):
        if expected([4]*19+[5], [1.]*9+[2., last], [1.]*10+[2.])[-1] != value:
            raise ValueError("strict doubling")
    prior = triple.evidence]=] test "${test}")
if(NOT body MATCHES "current > 2[*]previous" OR NOT test MATCHES "strict doubling"
   OR NOT test MATCHES "or q.* > 2[*]q")
    message(FATAL_ERROR "missing growth rule or oracle")
endif()
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${body}")
file(WRITE "${OUT}/retest.py" "${test}")
