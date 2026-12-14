cmake_minimum_required(VERSION 3.16)
if(EXISTS "${OUT}")
    message(FATAL_ERROR "Use a fresh directory")
endif()
set(pins 1fb39ba4d7e8a8b530670ab78d3e60a6339a409f2cfca4aa262f3def0174794f
    220c1459e7482f14d50f4e36515873bd7d43294f06af61f3f5f13269f30bcf12
    b2e7fafa23e197b899dd846dc603eeb3638699e6847f5022b4eb291c5ead3fee
    2e73b6a54f90c200954975c7993046833649a9253fa8970ce9a93473979c385a
    f73d8fafc2f75478ba2b603743b9c10784874b7e3221b135f180ba8c93996aa6)
foreach(name follow_probe.c follow_stream.c spatial.c spatial.h recombine.inc)
    list(POP_FRONT pins pin)
    file(SHA256 "${BASE}/${name}" sha)
    if(NOT sha STREQUAL pin)
        message(FATAL_ERROR "177 identity")
    endif()
endforeach()
file(MAKE_DIRECTORY "${OUT}")
foreach(name spatial.c spatial.h recombine.inc)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(READ "${BASE}/follow_probe.c" probe)
string(REPLACE "int vote = follow_step(&a, input, flag, out);" [=[if (flag != 1 && flag != 2) return 16;
        release_requested = flag == 2;
        int vote = follow_step(&a, input, 1, out);]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")
file(READ "${BASE}/follow_stream.c" stream)
string(REPLACE "    process_bins(s);" [=[    ap_complex_t change[48];
    if (mask && release_requested) {
        for (int k = 20; k < 68; ++k) {
            const ap_complex_t a = s->data[k], b = s->data[320-k];
            change[k-20] = (ap_complex_t){-.25f*(a.re+b.re), -.25f*(a.im-b.im)};
        }
    }
    process_bins(s);]=] stream "${stream}")
string(REPLACE "    if (mask) {" [=[    if (mask && release_requested) {
        for (int k = 20; k < 68; ++k) {
            const ap_complex_t t = change[k-20];
            s->data[k] = t;
            s->data[320-k] = (ap_complex_t){t.re, -t.im};
        }
    } else if (mask) {]=] stream "${stream}")
file(WRITE "${OUT}/follow_stream.c" "static int release_requested;\n${stream}")
