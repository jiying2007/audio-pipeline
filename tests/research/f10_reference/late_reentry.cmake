# FE-F10-95. Enter the restricted reentry state after ten released hops.
foreach(entry "follow_stream.c;28eb33efb4d017064bbee1da08c864d6d2205890026904010b0918ec6f71da0f"
              "follow_probe.c;ad3d1e5b3ab8b515c504d61f456dbfb7072710462d22d2e753a7004f467318bc"
              "retest.py;d77ae4dd408c572d3596c18790025a3cfca357829f54f53321bd8a4b8521d423")
    list(GET entry 0 name)
    list(GET entry 1 expected)
    file(SHA256 "${BASE}/${name}" actual)
    if(NOT actual STREQUAL expected)
        message(FATAL_ERROR "Unexpected FE-F10-93 source")
    endif()
endforeach()
foreach(name spatial.c spatial.h recombine.inc)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(READ "${BASE}/follow_stream.c" body)
string(REPLACE "f->run < 10" "f->run < 19" body "${body}")
string(REPLACE "return f->run == 10;" "return f->run >= 10;" body "${body}")
string(REPLACE "f->run == 10 &&" "f->run == 19 &&" body "${body}")
file(WRITE "${OUT}/follow_stream.c" "${body}")
file(READ "${BASE}/follow_probe.c" probe)
string(REPLACE "    for (int i = 0; i < 10; ++i) sustained(&a, 1);" [=[    for (int i = 0; i < 18; ++i) sustained(&a, 1);
    if (released(&a, 1, 0, 1) || a.run) return 24;
    for (int i = 0; i < 19; ++i) sustained(&a, 1);
    if (!released(&a, 1, 0, 1) || a.run != 19) return 25;
    if (released(&a, 0, 1, 0) || a.run) return 26;
    for (int i = 0; i < 10; ++i) sustained(&a, 1);]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")
file(READ "${BASE}/retest.py" test)
string(REPLACE "                        for j in range(i, 201):" [=[                        expected.add(i)
                        if i < 18 or not all(x in (4, 12) for x in bits[i-18:i+1]):
                            continue
                        for j in range(i, 201):]=] test "${test}")
file(WRITE "${OUT}/retest.py" "${test}")
