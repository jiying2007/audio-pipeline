# FE-F10-126. A denied rise can restart on the next hot frame only.
file(SHA256 "${BASE}/follow_stream.c" sha)
file(SHA256 "${BASE}/retest.py" test_sha)
if(NOT sha STREQUAL "786fb111e05ebc135e9f105c2bdc7a176036d969701ded5be177150c1875b6b7"
   OR NOT test_sha STREQUAL "6856744bd81479bc0d44a2ba5d8ab34762328bc2450b30fdc5f8cbc895487623")
    message(FATAL_ERROR "Expected FE-F10-120")
endif()
file(READ "${BASE}/follow_stream.c" src)
string(REPLACE "unsigned char run;" "unsigned char run, pending;" src "${src}")
string(REPLACE "f->run = 0;" "f->run = f->pending = 0;" src "${src}")
string(REPLACE "    int rise = 0;" "    const int confirm = f->pending;\n    f->pending = 0;\n    int rise = 0;" src "${src}")
string(REPLACE "        rise = current > previous+2*f->background && (fmax(ref, upper) <= fmax(ref, prev_high) || current > 2*previous);"
[=[        const int growing = current > previous+2*f->background;
        rise = confirm || (growing && (fmax(ref, upper) <= fmax(ref, prev_high) || current > 2*previous));
        f->pending = growing && !rise;]=] src "${src}")
file(READ "${BASE}/retest.py" test)
string(REPLACE "FE-F10-120" "FE-F10-126" test "${test}")
string(REPLACE "    return votes(adjusted, 19)"
[=[    for i in range(10, len(bits)-1):
        if (bits[i] in (5, 13) and bits[i+1] in (5, 13)
                and q[i-9] > 2 and q[i-9] > q[i-10]+.2 and i not in events):
            adjusted[i+1] |= 2
    return votes(adjusted, 19)]=] test "${test}")
string(REPLACE "    prior = triple.evidence"
[=[    if expected([4]*19+[5, 5], [1.]*9+[2., 3., 3.], [1.]*10+[2., 2.])[-2:] != [0, 2]:
        raise ValueError("delayed confirmation")
    if expected([4]*19+[5, 4, 5], [1.]*9+[2., 3., 2., 2.1], [1.]*10+[2.]*3)[-1]:
        raise ValueError("stale confirmation")
    prior = triple.evidence]=] test "${test}")
if(NOT src MATCHES "pending = growing" OR NOT test MATCHES "stale confirmation")
    message(FATAL_ERROR "incomplete change")
endif()
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${src}")
file(WRITE "${OUT}/retest.py" "${test}")
