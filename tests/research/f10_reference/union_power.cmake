# FE-F10-86. Keep the original power vote before testing the short window.
file(SHA256 "${BASE}/follow_stream.c" source)
if(NOT source STREQUAL "bc781e4aba25a14248996928149b04e4d50702f9c242c6fa9e2914f56a7a2535")
    message(FATAL_ERROR "Unexpected FE-F10-85 source")
endif()
file(READ "${BASE}/follow_stream.c" body)
string(REPLACE "        signs += f->sign[i];" [=[        signs += f->sign[i];
        levels += f->level[i];
        upper += f->high[i];]=] body "${body}")
string(REPLACE "    const unsigned history" [=[    if (f->background > 0 && f->reference > 0 &&
        levels > 2*f->background*n*fmax(1., upper/(n*f->reference))) return 2;
    levels = upper = 0;
    const unsigned history]=] body "${body}")
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${body}")
