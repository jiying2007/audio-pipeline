# FE-F10-98. No generated Python verifier.
file(SHA256 "${BASE}/follow_stream.c" actual)
if(NOT actual STREQUAL "c50410d3eba7f9b85c739b7156c8ac00afacb86f23d0ff4a3d82dc6383bb4a78")
    message(FATAL_ERROR "Unexpected stage")
endif()
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(READ "${BASE}/follow_stream.c" body)
set(anchor "    if (released(f, power, near, hot)) return 0;")
string(FIND "${body}" "${anchor}" hit)
if(hit LESS 0)
    message(FATAL_ERROR "Missing decision anchor")
endif()
string(REPLACE "${anchor}" [=[    int rise = 0;
    if (f->run == 19 && power && hot && !near && n >= 11) {
        const unsigned prior = (pos+101-10)%101;
        const double prev_mid = (levels-mid)+f->level[prior];
        const double prev_high = (upper-high)+f->high[prior];
        const double ref = 10*f->reference;
        rise = levels*fmax(ref, prev_high) > 2*prev_mid*fmax(ref, upper);
    }
    if (released(f, power, near || rise, hot)) return 0;]=] body "${body}")
file(WRITE "${OUT}/follow_stream.c" "${body}")
