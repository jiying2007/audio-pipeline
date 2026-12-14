# Apply only to a private copy of the FE-F10-81 build.
file(SHA256 "${BASE}/follow_stream.c" source)
if(NOT source STREQUAL "191eaf0da6e4fadede592bdc98e0ddbf213f5adf990153c782df5dc68954bc75")
    message(FATAL_ERROR "Unexpected follow_stream")
endif()
file(READ "${BASE}/follow_stream.c" body)
string(REPLACE "        levels += f->level[i];\n        upper += f->high[i];" "" body "${body}")
string(REPLACE "    if (f->background > 0" [=[
    const unsigned history = n < 10 ? n : 10;
    for (unsigned age = 0; age < history; ++age) {
        const unsigned slot = (pos+101-age)%101;
        levels += f->level[slot];
        upper += f->high[slot];
    }
    if (f->background > 0]=] body "${body}")
string(REPLACE "2*f->background*n*fmax(1., upper/(n*f->reference))"
               "2*f->background*history*fmax(1., upper/(history*f->reference))" body "${body}")
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${body}")
