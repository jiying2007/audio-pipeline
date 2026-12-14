# FE-F10-114. Independent rolling-window implementation and sequence oracle.
file(SHA256 "${BASE}/follow_stream.c" c)
file(SHA256 "${BASE}/retest.py" py)
if(NOT c STREQUAL "006fe3a565feb4248f30b4cff015b478a6512fea1487d41e2e7a608a62b38156"
   OR NOT py STREQUAL "16a014a8b9d5ea78504d826000c946903641e0e6b2d247308f50e07fb39c94ee")
    message(FATAL_ERROR "Expected frozen FE-F10-99")
endif()
file(READ "${BASE}/follow_stream.c" body)
file(READ "${BASE}/retest.py" test)
string(REPLACE "rise = current > previous+2*f->background;"
[=[rise = current > 2*previous;
        if (!rise && n >= 12 && current > previous+2*f->background) {
            const unsigned last = (pos+100)%101, older = (prior+100)%101;
            const double older_mid = prev_mid-f->level[last]+f->level[older];
            const double older_high = prev_high-f->high[last]+f->high[older];
            rise = previous > older_mid/fmax(1., older_high/ref);
        }]=] body "${body}")
string(REPLACE "q[i-9] > q[i-10]+2/10"
[=[(
        q[i-9] > 2*q[i-10] or
        (i >= 11 and q[i-9] > q[i-10]+2/10 and q[i-10] > q[i-11]))]=] test "${test}")
string(REPLACE "FE-F10-99" "FE-F10-114" test "${test}")
string(REPLACE "    prior = triple.evidence"
[=[    for last, value in ((2.5, 0), (4., 0), (4.01, 2)):
        if expected([4]*19+[5], [2.]*10+[last])[-1] != value:
            raise ValueError("flat onset or strict doubling")
    prior = triple.evidence]=] test "${test}")
if(NOT body MATCHES "older_mid" OR NOT test MATCHES "i >= 11" OR NOT test MATCHES "flat onset")
    message(FATAL_ERROR "Missing causal decision or oracle")
endif()
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${body}")
file(WRITE "${OUT}/retest.py" "${test}")
