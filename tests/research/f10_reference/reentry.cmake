# FE-F10-93. Preserve the initial release criterion.
foreach(entry "follow_stream.c;6b2f28d6b803357eb1d3ad629248390dd8e48a8037bf821032af88790b03426c"
              "follow_probe.c;32ff7f0020f8b417e5093dcf3de6c1812afff9f2e6b2b2b3a1d690f23955ee84"
              "retest.py;6e7a58e33da2ff566d07f986fa116482d0da251171f28c316ad5f915e39eee33")
    list(GET entry 0 name)
    list(GET entry 1 expected)
    file(SHA256 "${BASE}/${name}" actual)
    if(NOT actual STREQUAL expected)
        message(FATAL_ERROR "Unexpected FE-F10-90 source")
    endif()
endforeach()
foreach(name spatial.c spatial.h recombine.inc)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(READ "${BASE}/follow_stream.c" body)
string(REPLACE "static int decision" [=[static int released(follow_stream *f, int power, int near, int hot) {
    if (f->run == 10 && power && !(near && hot)) return 1;
    return sustained(f, power && !near && !hot);
}

static int decision]=] body "${body}")
string(REPLACE "if (sustained(f, power && !near && !hot))" "if (released(f, power, near, hot))" body "${body}")
file(WRITE "${OUT}/follow_stream.c" "${body}")
file(READ "${BASE}/follow_probe.c" probe)
string(REPLACE "    if (a.run != 10" [=[    if (!released(&a, 1, 0, 1) || !released(&a, 1, 1, 0)) return 20;
    if (released(&a, 1, 1, 1) || a.run) return 21;
    for (int i = 1; i <= 10; ++i)
        if (released(&a, 1, 0, 0) != (i == 10)) return 22;
    if (released(&a, 0, 0, 0) || a.run) return 23;
    for (int i = 0; i < 10; ++i) sustained(&a, 1);
    if (a.run != 10]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")
file(READ "${BASE}/retest.py" test)
string(REPLACE "if removed != [i for i in sorted(previous) if set(range(i-9, i+1)) <= previous]:" "if not {i for i in sorted(previous) if set(range(i-9, i+1)) <= previous} <= set(removed):" test "${test}")
string(REPLACE "            if removed != [i for i, v in enumerate(bits) if i >= 9 and all(x in (4, 12) for x in bits[i-9:i+1])]:" [=[            expected = set()
            for i in range(9, 201):
                if all(x in (4, 12) for x in bits[i-9:i+1]):
                    for j in range(i, 201):
                        if not bits[j] & 4 or bits[j] & 3 == 3:
                            break
                        expected.add(j)
            if sorted(expected) != removed:]=] test "${test}")
file(WRITE "${OUT}/retest.py" "${test}")
