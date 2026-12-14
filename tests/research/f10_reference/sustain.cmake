# FE-F10-90. Generate a private candidate and exact consecutive-frame oracle.
file(SHA256 "${BASE}/follow_stream.c" source)
file(SHA256 "${CMAKE_CURRENT_LIST_DIR}/release_retest.py" harness)
if(NOT source STREQUAL "b97f497f50b25940b7f79945de7d087e958bf0328a336bdb1506c134a00a6309"
   OR NOT harness STREQUAL "24ec1e943c30a43918670b7feb754014782b53383cf01e19831db90aa09f9f02")
    message(FATAL_ERROR "Unexpected FE-F10-89 source")
endif()
file(READ "${BASE}/follow_stream.c" body)
string(REPLACE "    signed char sign[101];" "    signed char sign[101];\n    unsigned char run;" body "${body}")
string(REPLACE "    f->background = mid;" "    f->run = 0;\n    f->background = mid;" body "${body}")
string(REPLACE "static int decision" [=[static int sustained(follow_stream *f, int release) {
    if (!release) f->run = 0;
    else if (f->run < 10) ++f->run;
    return f->run == 10;
}

static int decision]=] body "${body}")
string(REPLACE "if (power && !near && !hot)" "if (sustained(f, power && !near && !hot))" body "${body}")
string(REPLACE "    if (!active) return" "    if (!active) f->run = 0;\n    if (!active) return" body "${body}")
foreach(name spatial.c spatial.h recombine.inc)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${body}")
file(READ "${BASE}/follow_probe.c" probe)
string(REPLACE "    return 0;\n}\n\nint main" [=[    if (follow_init(&a, quiet, 1, 1)) return 15;
    for (int i = 1; i <= 300; ++i)
        if (sustained(&a, 1) != (i >= 10)) return 16;
    if (a.run != 10 || sustained(&a, 0) || a.run) return 17;
    sustained(&a, 1);
    if (follow_step(&a, input, 0, out) || a.run) return 18;
    sustained(&a, 1);
    if (follow_init(&a, quiet, 1, 1) || a.run) return 19;
    return 0;
}

int main]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")
file(READ "${CMAKE_CURRENT_LIST_DIR}/release_retest.py" test)
string(REPLACE "    traces = []" [=[    instant = triple.evidence("89.results", "3fd6d6d7f88ed10ad9c9356d1c6805bbf5c6c4516a4e41e709e9808ff2e44117")["released"]
    traces = []]=] test "${test}")
string(REPLACE "        if n == 201:" [=[        previous = set(instant[len(released)])
        if removed != [i for i in sorted(previous) if set(range(i-9, i+1)) <= previous]:
            raise ValueError("sustained positions")
        if n == 201:]=] test "${test}")
string(REPLACE "if v in (4, 12)]" "if i >= 9 and all(x in (4, 12) for x in bits[i-9:i+1])]" test "${test}")
file(WRITE "${OUT}/retest.py" "${test}")
