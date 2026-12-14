cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "7e1d3cf5dc26a200b5613c2246714eea759403f4829445d71c3dd5f7b60cdf80" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-229 and fresh output")
endif()
file(READ "${BASE}" code)
string(REPLACE "        memcpy(c->snapshot, s->weights, sizeof(c->snapshot));" "" code "${code}")
string(REPLACE "    if (missing) return;" [=[    if (missing) {
        /* Keep the original snapshot across overlapping repairs. */
        if (!s->missing && !c->live && s->active_taps == 768 && s->taps == 768)
            memcpy(c->snapshot, s->weights, sizeof(c->snapshot));
        return;
    }]=] code "${code}")
if(NOT code MATCHES "!s->missing && !c->live")
    message(FATAL_ERROR "Snapshot hook missing")
endif()
file(WRITE "${OUT}" "${code}")
