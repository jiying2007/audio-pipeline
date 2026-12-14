# FE-F10-89. Reuse the frozen decisions, allowing current-hop release only.
file(SHA256 "${BASE}/follow_stream.c" source)
if(NOT source STREQUAL "c5ada6a325f3f81bac3584372b62833feb7c5de8e78043cf5033ee44cab1fc9f")
    message(FATAL_ERROR "Unexpected FE-F10-86 source")
endif()
file(READ "${BASE}/follow_stream.c" body)
string(REPLACE "    if (fmax(total, agreement) >= n/sqrt(2.)) return 1;"
               "    const int spatial = fmax(total, agreement) >= n/sqrt(2.);" body "${body}")
string(REPLACE "    if (f->background > 0" "    const int power = f->background > 0" body "${body}")
string(REPLACE "upper/(n*f->reference))) return 2;" "upper/(n*f->reference));" body "${body}")
string(FIND "${body}" "    if (fmax(recent, aligned)" first)
string(FIND "${body}" "\n}\n\nint follow_step" last)
if(first LESS 0 OR last LESS_EQUAL first)
    message(FATAL_ERROR "Missing short decision")
endif()
string(SUBSTRING "${body}" 0 ${first} prefix)
string(SUBSTRING "${body}" ${last} -1 suffix)
set(decision [=[    const int near = fmax(recent, aligned) >= history/sqrt(2.);
    const int hot = f->background > 0 && f->reference > 0 &&
        levels > 2*f->background*history*fmax(1., upper/(history*f->reference));
    if (power && !near && !hot) return 0;
    if (spatial) return 1;
    return power || (near && hot) ? 2 : 0;]=])
foreach(name spatial.c spatial.h recombine.inc follow_probe.c)
    configure_file("${BASE}/${name}" "${OUT}/${name}" COPYONLY)
endforeach()
file(WRITE "${OUT}/follow_stream.c" "${prefix}${decision}${suffix}")
