# FE-F10-85. Only suppress unconfirmed short-window votes.
file(SHA256 "${BASE}/follow_stream.c" source)
if(NOT source STREQUAL "bfe7d374eb1a5f7a1cd23b47dff2753b4cb8c3ca7f2c3826bcd88c28a8f5ab12")
    message(FATAL_ERROR "Unexpected FE-F10-84 source")
endif()
file(READ "${BASE}/follow_stream.c" body)
string(REPLACE "    for (unsigned age" "    double recent = 0;\n    int direction = 0;\n    for (unsigned age" body "${body}")
string(REPLACE "        levels +=" "        recent += f->peak[slot];\n        direction += f->sign[slot];\n        levels +=" body "${body}")
string(REPLACE "    if (f->background > 0" [=[
    const double aligned = fabs((double)direction)*sqrt(fmax(0., recent/history));
    if (fmax(recent, aligned) < history/sqrt(2.)) return 0;
    if (f->background > 0]=] body "${body}")
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${body}")
